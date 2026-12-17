# Ưu tiên lỗi theo tác động người dùng và mục tiêu sản phẩm

> **Trọng tâm bài học:** Chuyển báo cáo lỗi thành quyết định phân bổ nguồn lực dựa trên công việc người dùng bị cản, phạm vi tác động và mục tiêu sản phẩm. **Nguyên tắc cốt lõi:** Kiểm tra cổng rủi ro trước khi so điểm backlog; chỉ coi việc xử lý hoàn tất khi có bằng chứng đúng nhóm người dùng và đã quản lý phần hậu quả còn lại.

## Mục tiêu học tập

Sau bài học, người học có thể:

- Phân biệt mức độ nghiêm trọng của lỗi với độ ưu tiên xử lý bằng tình huống cụ thể.
- Lập hồ sơ tác động gồm đối tượng, công việc bị cản trở, mẫu số và khả năng khắc phục tạm thời.
- Phân loại trường hợp cần chuyển đánh giá khẩn, thay vì chờ chấm điểm backlog.
- Tính giờ người dùng mất thêm theo tuần và nêu giới hạn của phép so sánh theo công sức.
- Dùng mục tiêu sản phẩm để phân xử giữa những lỗi có rủi ro tương đương mà không bỏ qua dữ liệu, quyền riêng tư hay khả năng tiếp cận.
- Ghi lại quyết định, người chịu trách nhiệm, điều kiện xem xét lại và bằng chứng cần có trước khi đóng lỗi.

## 1. Bối cảnh và phạm vi

Một lỗi được báo nhiều chưa chắc là lỗi gây thiệt hại lớn nhất. Một lỗi chỉ xuất hiện ở một nhóm nhỏ vẫn có thể khiến cả nhóm đó không dùng được sản phẩm. Người quản lý sản phẩm cần biến các báo cáo rời rạc thành quyết định có căn cứ: bảo vệ ai trước, cần giảm tác động ngay hay có thể xếp lịch, và chấp nhận hoãn việc gì để xử lý lỗi.

Trong quản lý sản phẩm, ưu tiên lỗi là một phần của quyết định phân bổ nguồn lực. Nó liên hệ trực tiếp với vấn đề người dùng, giả thuyết giá trị, định vị sản phẩm, lộ trình, kế hoạch ra mắt và số liệu sau phát hành. Sửa lỗi không chỉ làm cho phần mềm “đúng hơn”; nó giúp lời hứa của sản phẩm tiếp tục đáng tin.

Bài học bàn về quyết định sản phẩm và phối hợp xử lý phòng vệ. Việc chẩn đoán nguyên nhân kỹ thuật, thay đổi hệ thống và ứng phó sự cố chuyên biệt thuộc về những người có thẩm quyền tương ứng.

## 2. Tách ba câu hỏi thường bị gộp làm một

### Lỗi này nghiêm trọng đến đâu?

**Mức độ nghiêm trọng, hay severity**, mô tả hậu quả khi lỗi xảy ra. Ví dụ: người dùng mất nội dung đã lưu, không hoàn thành được công việc chính, phải làm lại một bước, hoặc chỉ thấy bố cục lệch.

Severity không nên thay đổi chỉ vì người báo lỗi giữ chức vụ cao. Cũng không nên chỉ nhìn vào tỷ lệ toàn bộ người dùng: một lỗi chặn hoàn toàn thao tác lưu đối với người dùng trình đọc màn hình vẫn gây hậu quả nghiêm trọng cho nhóm đó.

### Vì sao phải làm vào lúc này?

**Độ ưu tiên, hay priority**, là quyết định thứ tự và thời điểm phân bổ nguồn lực. Priority xem xét severity cùng phạm vi, diễn biến, độ gấp, mục tiêu sản phẩm, giải pháp tạm thời, công sức và rủi ro của việc sửa.

Một lỗi có thể giữ nguyên severity nhưng đổi priority. Chẳng hạn, lỗi xuất báo cáo vốn ít được dùng nay xuất hiện trong công việc mà nhiều khách hàng phải hoàn thành trong tuần này. Hậu quả trên mỗi lần gặp lỗi không đổi, nhưng chi phí của việc chờ đợi tăng lên.

### Điều gì phải được làm ngay để ngăn tác động tiếp diễn?

**Giảm thiểu tác động** khác với **sửa tận gốc**. Nhóm có thể cần dừng mở rộng một đợt phát hành hoặc tạm hạn chế một chức năng qua cơ chế đã được phê duyệt trong khi điều tra nguyên nhân. Đó không có nghĩa lỗi đã được sửa xong.

Tách hai loại việc giúp tránh tình huống “bản sửa mất một tuần nên chưa làm gì được”. Tuy nhiên, biện pháp giảm thiểu cũng có rủi ro và cần chủ sở hữu kỹ thuật quyết định, xác minh; PM không tự giả định rằng quay lui hoặc tắt tính năng luôn an toàn.

| Khái niệm | Câu hỏi chính | Ví dụ đầu ra |
|---|---|---|
| Severity | Khi gặp lỗi, người dùng chịu hậu quả gì? | Không thể lưu công việc; nội dung có nguy cơ mất |
| Priority | Nên huy động nguồn lực vào lúc nào, trước việc gì? | Xử lý trước các cải tiến onboarding đang lên kế hoạch |
| Giảm thiểu | Làm gì để hạn chế tác động đang tiếp diễn? | Đề nghị người phụ trách sự cố đánh giá phương án hạn chế phát hành |
| Sửa tận gốc | Làm gì để loại bỏ nguyên nhân và tránh tái diễn? | Thay đổi đã được kiểm thử, triển khai và theo dõi |

Tham khảo cách phân biệt hậu quả với độ khẩn trong [Atlassian: Understanding incident severity levels](https://www.atlassian.com/incident-management/kpis/severity-levels/). Các nhãn ưu tiên minh họa trong bài là quy ước học tập riêng, không phải bản sao thang severity của Atlassian.

## 3. Bắt đầu từ một hồ sơ tác động tối thiểu

Một phiếu lỗi tốt không chỉ ghi “không hoạt động”. Nó đủ rõ để những người khác nhau hiểu cùng một vấn đề và biết phần nào còn chưa chắc chắn.

| Trường thông tin | Nội dung cần ghi |
|---|---|
| Công việc người dùng | Người dùng đang cố hoàn thành việc gì, ở bước nào? |
| Kỳ vọng và thực tế | Điều gì đáng lẽ xảy ra, điều gì thực sự xảy ra? |
| Nhóm bị ảnh hưởng | Người dùng mới/cũ, gói dịch vụ, nền tảng, ngôn ngữ hoặc nhu cầu tiếp cận liên quan |
| Phạm vi và thời gian | Bao nhiêu người dùng hoặc tác vụ, trên mẫu số nào, trong khoảng quan sát nào? |
| Hậu quả | Bị chặn, mất công, mất dữ liệu, giảm khả năng tiếp cận, hay chỉ khó chịu về hiển thị? |
| Khôi phục và cách tạm | Có lấy lại kết quả được không? Cách tạm có dùng được với chính nhóm bị ảnh hưởng không? |
| Bằng chứng | Nguồn báo cáo, phiên bản liên quan, độ tin cậy, dữ kiện đã xác minh |
| Diễn biến | Mới xuất hiện, ổn định, tăng lên hay giảm sau biện pháp giảm thiểu? |
| Liên hệ sản phẩm | Lời hứa cốt lõi, mục tiêu hoặc điều kiện ra mắt nào bị ảnh hưởng? |
| Trách nhiệm | Ai điều phối, ai xác minh tác động, ai quyết định kỹ thuật, khi nào xem lại? |

Không bắt người báo thu thập đủ mọi trường trước khi tiếp nhận một nguy cơ nghiêm trọng. “Đã có dấu hiệu mất dữ liệu, chưa rõ phạm vi” là lý do để điều tra và chuyển đúng người phụ trách, không phải lý do để đẩy phiếu về cuối hàng đợi.

### Ví dụ chuyển từ mô tả mơ hồ sang mô tả hữu ích

**Mơ hồ:** “Màn hình bắt đầu bị lỗi, cần sửa gấp.”

**Hữu ích hơn:** “Trong bảy ngày quan sát, 240 trong 2.400 người dùng mới đủ điều kiện gặp lỗi ở bước tạo bảng công việc đầu tiên. Họ có thể bỏ hướng dẫn và tạo bảng từ trang chính, nhưng phải thực hiện lại một số bước. Ước lượng thời gian tăng thêm là 15 phút/người bị ảnh hưởng; con số này cần kiểm tra bằng nghiên cứu ngắn với người dùng. Chưa thấy dấu hiệu mất nội dung. Lỗi cản trở mục tiêu tăng tỷ lệ hoàn thành thiết lập tuần này.”

Ở ví dụ thứ hai, số người bị ảnh hưởng là dữ kiện quan sát của tình huống giả định; thời gian tăng thêm là ước lượng. Hai mức độ chắc chắn phải được ghi khác nhau.

Chỉ thu thập dữ liệu cần thiết. Không đưa thông tin nhận dạng, bí mật truy cập hoặc nội dung riêng tư của người dùng vào phiếu được chia sẻ rộng. Với nghi vấn liên quan quyền riêng tư hoặc an toàn dữ liệu, ghi mô tả tác động đã lược bỏ chi tiết nhạy cảm và chuyển bằng chứng qua kênh hạn chế quyền truy cập theo quy trình của tổ chức.

## 4. Đánh giá tác động bằng nhiều chiều

### 4.1. Mức độ cản trở công việc

Hãy mô tả hậu quả bằng ngôn ngữ người dùng:

- Không thể bắt đầu hoặc hoàn thành công việc cốt lõi.
- Hoàn thành được nhưng kết quả sai hoặc không còn đáng tin.
- Phải làm lại, chờ đợi hoặc nhờ hỗ trợ.
- Bị giảm sự rõ ràng, thuận tiện hoặc tính nhất quán về hiển thị.

Phân biệt kết quả sai với thông báo lỗi rõ ràng. Một thao tác âm thầm cho ra kết quả không chính xác có thể nguy hiểm hơn thao tác thất bại nhưng có thông báo và không làm thay đổi dữ liệu.

### 4.2. Phạm vi, tần suất và thời gian tồn tại

Ba đại lượng này khác nhau:

- **Phạm vi:** Có bao nhiêu người hoặc đơn vị công việc bị ảnh hưởng?
- **Tần suất:** Một người hoặc tác vụ có thể gặp lỗi bao nhiêu lần?
- **Thời gian:** Tác động kéo dài bao lâu và còn tiếp tục trong thời gian chờ không?

Không coi 500 sự kiện lỗi là 500 người dùng. Một người thử lại nhiều lần có thể tạo ra nhiều sự kiện. Ngược lại, thiếu sự kiện lỗi cũng không chứng minh không có tác động: người dùng có thể không mở được màn hình để hệ thống ghi nhận sự kiện.

Chọn mẫu số theo câu hỏi. Tỷ lệ gặp lỗi ở thao tác xuất báo cáo nên dùng số người thực sự thực hiện hoặc đủ điều kiện thực hiện thao tác đó, không mặc nhiên chia cho toàn bộ người dùng hoạt động. Khi so sánh các báo cáo, phải thống nhất khoảng thời gian và đơn vị đo.

### 4.3. Khả năng phục hồi và chất lượng giải pháp tạm thời

Một cách tạm chỉ có giá trị nếu người bị ảnh hưởng thực sự sử dụng được, biết cách sử dụng và không phải chấp nhận rủi ro không hợp lý.

Ví dụ, “nhờ đồng nghiệp làm hộ” không phải giải pháp bền vững cho lỗi khả năng tiếp cận. “Làm lại từ đầu” không giải quyết việc mất nội dung đã bỏ công tạo ra. “Chuyển sang thiết bị khác” có thể không khả thi với người không sở hữu thiết bị đó.

Ghi rõ chi phí của cách tạm: thời gian thêm, khả năng bỏ cuộc, công việc của hỗ trợ và nguy cơ phát sinh sai sót. Không hạ priority chỉ vì kỹ sư có thể vượt qua lỗi bằng một thao tác mà người dùng thông thường không biết.

### 4.4. Khả năng tiếp cận và nhóm ít được quan sát

Những nhóm ít người dùng hoặc ít gửi phản hồi có thể bị bỏ sót nếu nhóm chỉ xếp hạng bằng số vé hỗ trợ. Với lỗi tiếp cận, hãy xem tỷ lệ trong nhóm liên quan và mức độ bị chặn công việc.

Ví dụ, 18 người gặp lỗi trong một nhóm 60 người dùng trình đọc màn hình tương đương 30% nhóm được quan sát. Chia 18 cho tổng số 40.000 người dùng sẽ che khuất vấn đề. Mẫu 60 người cũng không mặc nhiên đại diện cho toàn bộ nhóm; cần ghi nguồn và giới hạn của quan sát.

### 4.5. Rủi ro tích lũy

Lỗi giao diện nhỏ nhưng lặp lại nhiều lần có thể làm mất niềm tin. Nhiều lỗi riêng lẻ cùng nằm trên một hành trình có thể khiến người dùng bỏ cuộc dù không lỗi nào được gắn mức cao nhất.

Bên cạnh từng phiếu lỗi, PM nên nhìn toàn bộ hành trình: các lỗi đang cùng làm suy yếu lời hứa nào của sản phẩm? Điều này giúp nhận ra vấn đề có tính hệ thống và tránh chỉ sửa những biểu hiện dễ thấy.

## 5. Đặt cổng rủi ro trước khi xếp hạng backlog

Không đưa mọi lỗi vào cùng một công thức rồi lấy điểm cao nhất. Trước tiên, kiểm tra xem có dấu hiệu cần quy trình xử lý khẩn hay không.

Những tín hiệu cần chuyển ngay cho người phụ trách phù hợp gồm:

- Mất hoặc sai lệch dữ liệu đang tiếp diễn, chưa có cách phục hồi đáng tin cậy.
- Nguy cơ lộ thông tin riêng tư hoặc truy cập ngoài phạm vi được phép.
- Kết quả liên quan giao dịch hoặc quyền lợi người dùng có thể không chính xác.
- Công việc cốt lõi bị ngừng trên diện rộng, hoặc một nhóm người dùng bị loại khỏi công việc thiết yếu mà không có cách thay thế chấp nhận được.
- Điều kiện an toàn, tuân thủ hoặc cam kết bắt buộc có nguy cơ không được đáp ứng.

Đây là **tín hiệu để đánh giá khẩn và có chủ sở hữu**, không phải kết luận rằng mọi trường hợp đều có cùng nhãn. Phân loại cuối cùng cần dựa trên tác động đã biết và chính sách của tổ chức. Khi hậu quả tiềm tàng lớn nhưng thông tin còn ít, ưu tiên làm rõ và hạn chế tác động; không chờ có đủ thống kê đẹp mới hành động.

PM cần làm rõ các câu hỏi sản phẩm: ai đang chịu ảnh hưởng, có nên tiếp tục mở rộng phát hành không, cần thông báo điều gì cho ai, việc nào phải hoãn. Người phụ trách sự cố, kỹ thuật, bảo mật, quyền riêng tư hoặc pháp chế sẽ tham gia theo loại rủi ro. Việc liên hệ bên ngoài và nội dung thông báo cần theo thẩm quyền, không để từng thành viên tự đưa ra cam kết.

### Sơ đồ từ báo cáo đến quyết định có thể xem lại

```mermaid
flowchart TD
    A["Tiếp nhận báo cáo đã lược bỏ dữ liệu nhạy cảm"] --> B["Ghi công việc, nhóm bị ảnh hưởng và mẫu số"]
    B --> C{"Có tín hiệu vượt cổng rủi ro?"}
    C -->|Có hoặc nghi ngờ hậu quả lớn| D["Chuyển người phụ trách phù hợp"]
    D --> E["Đánh giá giảm thiểu và điều tra có chủ sở hữu"]
    C -->|Chưa thấy| F["Đánh giá tác động và độ chắc chắn"]
    E -->|Khi tác động được kiểm soát phù hợp| F
    F --> G["So sánh mục tiêu, công sức và phụ thuộc"]
    G --> H["Ghi quyết định, việc hoãn và mốc xem lại"]
    H --> I["Thực hiện và xác minh đúng nhóm người dùng"]
    I --> J{"Đủ bằng chứng đạt tiêu chí đóng?"}
    J -->|Chưa hoặc có dữ kiện mới| B
    J -->|Có| K["Đóng phần sửa và giữ việc hậu quả còn lại"]
```

Nhánh chuyển khẩn không phải bước chờ đủ hồ sơ rồi mới phản ứng. Khi tác động chưa được kiểm soát, tiếp tục theo quy trình sự cố; không ép quay lại tranh thứ tự backlog chỉ để hoàn tất sơ đồ.

## 6. Dùng mức ưu tiên có định nghĩa chung

Bảng dưới là một **quy ước minh họa**, không phải chuẩn bắt buộc hay cam kết thời gian xử lý chung cho mọi doanh nghiệp.

| Mức | Tiêu chí minh họa | Cách tổ chức xử lý |
|---|---|---|
| P0 | Tác động đặc biệt nghiêm trọng đang tiếp diễn, cần huy động xử lý khẩn theo quy trình sự cố | Chỉ định người điều phối, đánh giá giảm thiểu ngay, cập nhật liên tục theo nhịp đã thống nhất |
| P1 | Công việc quan trọng bị chặn hoặc hậu quả lớn trong một nhóm xác định, không có cách tạm chấp nhận được | Đưa vào ưu tiên gần nhất, xem xét dừng hoặc đổi việc đang làm, xác định mốc kiểm tra ngắn |
| P2 | Có ảnh hưởng rõ đến hiệu quả hoặc mục tiêu sản phẩm nhưng còn cách tạm hợp lý, chưa qua cổng khẩn | So sánh với các việc cùng mức và lập lịch có điều kiện |
| P3 | Tác động thấp, chủ yếu về hoàn thiện trải nghiệm, không chặn công việc hay che giấu thông tin quan trọng | Ghi nhận trong backlog, gom theo bối cảnh phù hợp và xem lại định kỳ |

Cần thống nhất riêng **thời gian tiếp nhận**, **thời gian đánh giá**, **thời gian giảm thiểu** và **thời gian sửa tận gốc**. Nhãn P1 không tự động nghĩa là “sửa xong trong ngày”. Nếu tổ chức có SLA hoặc cam kết hợp đồng, dùng chính cam kết đó khi ra quyết định thay vì tự đặt thời hạn mới.

Một lỗi nhìn như hình thức vẫn có thể là P1 nếu làm thông tin quan trọng không đọc được hoặc khiến một nhóm không thao tác được. Phân loại theo hậu quả, không theo tên thành phần như “CSS”, “nút bấm” hay “backend”.

## 7. Gắn ưu tiên với mục tiêu sản phẩm mà không bóp méo quyết định

Mục tiêu sản phẩm giúp trả lời: trong số các lỗi có mức rủi ro tương đương, lỗi nào đang làm suy yếu giá trị quan trọng nhất?

Giả sử mục tiêu là tăng tỷ lệ người dùng mới hoàn thành thiết lập ban đầu. Một lỗi chặn tạo bảng công việc đầu tiên có liên hệ trực tiếp với mục tiêu đó. Lỗi xuất dữ liệu có thể liên hệ gián tiếp hơn, nhưng vẫn cần được đánh giá theo tác động thực tế và lời hứa với người dùng.

Có thể lập bản đồ ngắn:

```text
Lỗi → Công việc bị cản → Giá trị bị mất → Chỉ số liên quan → Quyết định cần đưa ra
```

Ví dụ:

```text
Không lưu được bảng đầu tiên
→ Người dùng mới không bắt đầu quản lý công việc
→ Chưa nhận được giá trị ban đầu của sản phẩm
→ Tỷ lệ hoàn thành thiết lập, thời gian đến giá trị đầu tiên
→ Sửa trước hay sau một cải tiến onboarding đang dự kiến?
```

Tránh ba suy luận sai:

1. **“Không nằm trong OKR nên không cần sửa.”** Mục tiêu tăng trưởng không loại bỏ trách nhiệm duy trì độ tin cậy, khả năng tiếp cận và các giới hạn rủi ro.
2. **“Sửa lỗi sẽ tăng chỉ số đúng bằng số người đang gặp lỗi.”** Loại bỏ lỗi chỉ khôi phục cơ hội hoàn thành; người dùng vẫn có thể không tiếp tục vì nguyên nhân khác.
3. **“Khách hàng doanh thu cao luôn được làm trước.”** Cam kết cụ thể là một đầu vào hợp lệ, nhưng không tự động lấn át hậu quả nghiêm trọng với nhóm còn lại.

Một cách tổ chức đánh đổi giữa phát triển tính năng và độ tin cậy là chính sách đã thỏa thuận trước về mục tiêu dịch vụ và ngân sách lỗi, như [Google SRE: Example Error Budget Policy](https://sre.google/workbook/error-budget-policy/). Đây là mô hình tham khảo cho quyết định nguồn lực, không phải công thức chấm từng lỗi hay lý do chấp nhận mất dữ liệu.

Nếu một yêu cầu thực chất là thay đổi hành vi đã được thiết kế chứ không phải sai lệch so với hành vi đã thống nhất, hãy ghi nhận như nhu cầu hoặc cơ hội cải tiến. Không dùng nhãn “bug khẩn” để đưa tính năng mới đi vòng quy trình ưu tiên.

## 8. Định lượng đủ dùng, không tạo cảm giác chính xác giả

### So sánh trong cùng một loại tác động

Với các lỗi chủ yếu làm mất thời gian và đã qua cổng rủi ro, một phép tính tham khảo là:

```text
Giờ người dùng mất thêm mỗi tuần
= Số người dùng duy nhất đủ điều kiện trong tuần
  × Tỷ lệ người dùng đó bị ảnh hưởng trong tuần
  × Số phút mất thêm trung bình trên mỗi người bị ảnh hưởng trong tuần
  ÷ 60
```

Công thức dùng đơn vị **người dùng duy nhất theo tuần**, không trộn tỷ lệ lỗi trên mỗi lần thao tác với tỷ lệ người dùng bị ảnh hưởng. Nếu tính theo tác vụ, phải đổi toàn bộ các đầu vào sang tác vụ và xử lý riêng việc một người lặp nhiều lần.

Giả sử hai lỗi có dữ liệu minh họa sau:

| Lỗi | Người đủ điều kiện/tuần | Tỷ lệ bị ảnh hưởng | Người bị ảnh hưởng/tuần | Phút mất thêm/người/tuần | Tổng giờ mất thêm/tuần |
|---|---:|---:|---:|---:|---:|
| B: Phải làm lại bước thiết lập | 2.400 | 10% | 240 | 15 | 60 |
| C: Phải chờ và thử lại khi xuất báo cáo | 1.000 | 20% | 200 | 4 | Khoảng 13,3 |

Cách tính B: `2.400 × 0,10 × 15 ÷ 60 = 60 giờ/tuần`.

Cách tính C: `1.000 × 0,20 × 4 ÷ 60 ≈ 13,3 giờ/tuần`.

Nếu B cần 3–6 ngày công và C cần 1 ngày công, tỷ số tham khảo là:

- B: khoảng 10–20 giờ người dùng tiết kiệm được mỗi tuần trên một ngày công sửa lỗi.
- C: khoảng 13,3 giờ người dùng tiết kiệm được mỗi tuần trên một ngày công sửa lỗi.

Khoảng của B bao trùm giá trị của C. Vì vậy, phép tính chưa tạo ra một thứ tự chắc chắn. Nó gợi ý cần làm rõ công sức sửa B hoặc cân nhắc C nếu có thể hoàn thành độc lập trong một khoảng nguồn lực nhỏ.

### Những điều phép tính không nói được

- Đây không phải lợi nhuận, doanh thu hay ROI tài chính.
- Nó không đo đầy đủ mất niềm tin, khả năng bỏ cuộc, mất dữ liệu hoặc việc bị loại khỏi công việc thiết yếu.
- Nó chưa tính số tuần lỗi còn tồn tại, chi phí trì hoãn triển khai và rủi ro bản sửa.
- Nó giả định thời gian mất thêm được ước lượng hợp lý; nếu chỉ dựa trên vài cuộc phỏng vấn, phải ghi rõ giới hạn đó.
- Không được dùng tổng giờ nhỏ để hạ mức một lỗi đã vượt cổng rủi ro.

Độ tin cậy nên được ghi cạnh kết quả, chẳng hạn “tỷ lệ có dữ liệu quan sát; thời gian tăng thêm là ước lượng; công sức sửa còn khoảng rộng”. Không đơn giản nhân điểm với một hệ số tin cậy rồi đẩy lỗi ít được đo xuống cuối. Bằng chứng yếu về một hậu quả lớn có thể làm tăng ưu tiên điều tra.

## 9. Sản phẩm mẫu: bảo vệ độ tin cậy trước mục tiêu tăng trưởng

Toàn bộ tên sản phẩm, số liệu và ngân sách trong phần này là **giả định phục vụ học tập**, không mô tả một hệ thống thực tế.

Sản phẩm “Bảng Việc” giúp nhóm nhỏ tổ chức công việc. Mục tiêu hiện tại là cải thiện tỷ lệ người dùng mới hoàn thành thiết lập, nhưng sản phẩm cũng cam kết giữ nội dung đã lưu và cho phép những nhóm người dùng được hỗ trợ hoàn thành công việc chính.

Trong một tuần, nhóm có các báo cáo sau:

| Mã | Dữ kiện đang có | Cách tạm và độ chắc chắn | Đề xuất ban đầu |
|---|---|---|---|
| A | Đã xác minh nội dung đã lưu của 8 người dùng bị mất sau một thay đổi mới; phạm vi toàn bộ chưa rõ và chưa có cách phục hồi đáng tin cậy | Chưa có cách tạm được xác minh; tác động có thể còn tiếp diễn | P0 tạm thời theo quy ước của nhóm; chuyển xử lý sự cố và đánh giá giảm thiểu |
| B | 240/2.400 người dùng mới trong tuần phải làm lại một phần thiết lập | Có đường đi thay thế; ước lượng mất thêm 15 phút/người/tuần; sửa dự kiến 3–6 ngày công | P2, liên hệ trực tiếp mục tiêu kích hoạt |
| C | 200/1.000 người dùng xuất báo cáo trong tuần phải thử lại | Không sai dữ liệu đầu ra đã kiểm tra; mất thêm khoảng 4 phút/người/tuần; sửa dự kiến 1 ngày công | P2, có thể xếp cạnh B |
| D | 800 người dùng nhìn thấy khoảng cách giữa hai vùng giao diện không nhất quán | Nội dung vẫn đọc được, thao tác không bị cản; sửa dự kiến 0,5 ngày công | P3 |
| E | 18/60 người dùng trình đọc màn hình được quan sát không thể lưu công việc sau bản cập nhật | Không có cách thay thế chấp nhận được với nhóm đó; sửa dự kiến 2 ngày công | P1, khôi phục công việc cốt lõi cho nhóm bị chặn |

### Bước 1: Xử lý cổng rủi ro

A không chờ so điểm với D dù có ít báo cáo hơn. Cần giao người điều phối, xác minh diễn biến và đánh giá giảm thiểu, phục hồi theo quy trình. Chưa biết toàn bộ phạm vi không đồng nghĩa tác động nhỏ.

E không bị hạ thấp chỉ vì nhóm người dùng ít. Trở ngại là không lưu được công việc và không có cách tạm phù hợp, không phải một khác biệt hình thức. Với dữ kiện hiện có, nhóm xếp E trước các lỗi làm chậm công việc nhưng vẫn hoàn thành được.

### Bước 2: So sánh phần backlog còn lại

B phù hợp trực tiếp mục tiêu thiết lập ban đầu và tạo gánh nặng thời gian lớn hơn C theo ước lượng. Nhưng B có khoảng công sức rộng. C có thể hoàn thành nhanh hơn và giảm một phần tác động trong khi nhóm làm rõ B.

D có số người nhìn thấy cao nhất trong bảng nhưng hậu quả thấp hơn rõ rệt. “Nhiều người thấy” không đồng nghĩa “nhiều người bị chặn”.

### Bước 3: Biến thứ tự thành kế hoạch khả thi

Giả sử nhóm có 6 ngày công khả dụng cho tuần này, các việc có thể do những người đủ năng lực thực hiện theo phụ thuộc đã được kỹ thuật xác nhận. Sau đánh giá ban đầu, người phụ trách kỹ thuật ước lượng một biện pháp giảm thiểu A cần 1 ngày công; sửa tận gốc A vẫn chưa ước lượng được.

Một phương án phân bổ có điều kiện:

| Việc | Ngân sách ngày công | Kết quả cần có |
|---|---:|---|
| Giảm thiểu A | 1 | Xác minh biện pháp có hạn chế tác động; vẫn giữ hồ sơ A mở |
| Sửa và xác minh E | 2 | Người dùng trình đọc màn hình hoàn thành được thao tác lưu |
| Sửa và xác minh C | 1 | Luồng xuất báo cáo đạt tiêu chí đã thống nhất |
| Điều tra B trong giới hạn thời gian | 1 | Thu hẹp nguyên nhân và ước lượng; đưa ra quyết định có sửa trong đợt tiếp theo không |
| Dự phòng cho tác động phát sinh hoặc xác minh | 1 | Chỉ sử dụng theo diễn biến thực tế |
| **Tổng** | **6** | Không cam kết vượt năng lực |

Ngày công là lượng công sức, không tự động bằng số ngày lịch. Kế hoạch còn phụ thuộc người có kỹ năng phù hợp, các việc có làm song song được không và thời gian chờ phát hành.

Đây cũng không phải cam kết giữ lịch bất kể tình huống. Nếu A tiếp tục gây mất dữ liệu, việc C hoặc điều tra B có thể phải hoãn. Nếu giảm thiểu A hiệu quả và ước lượng B được thu hẹp, nhóm xem lại phần nguồn lực còn lại. PM ghi rõ việc tăng mục tiêu kích hoạt đang bị hoãn một phần để bảo vệ độ tin cậy cốt lõi, thay vì âm thầm giữ cả hai lời hứa.

### Bước 4: Hoàn chỉnh hồ sơ quyết định và điều kiện nghiệm thu

Bảng phân bổ trên là đầu ra kế hoạch cho cả năm lỗi. Dưới đây là hồ sơ đã điền cho E để nối từ báo cáo, quyết định đến kiểm chứng, thay vì dừng ở nhãn P1:

| Trường | Hồ sơ quyết định E |
|---|---|
| Công việc và sai lệch | Người dùng trình đọc màn hình cần lưu công việc; thực tế 18/60 người được quan sát không lưu được sau cập nhật |
| Bằng chứng và giới hạn | Tỷ lệ 30% chỉ mô tả nhóm 60 người được quan sát trong tuần, chưa đại diện mọi người dùng trình đọc màn hình |
| Hậu quả và cách tạm | Công việc cốt lõi bị chặn; chưa có cách thay thế chấp nhận được, không coi nhờ đồng nghiệp là khắc phục |
| Severity và priority | Hậu quả nghiêm trọng với nhóm bị chặn; đề xuất P1 theo bảng minh họa của nhóm, không đổi thành P3 vì số tuyệt đối nhỏ |
| Quyết định nguồn lực | Dành 2 ngày công sửa và xác minh E, sau ưu tiên giảm thiểu A; chưa đưa B vào cam kết sửa, hoãn D |
| Trách nhiệm | PM điều phối đánh đổi; người phụ trách kỹ thuật quyết định phương án sửa; QA cùng chuyên gia tiếp cận xác minh |
| Mốc xem lại | Cập nhật cuối mỗi ngày làm việc trong đợt xử lý; đánh giá lại ngay khi A còn gây mất dữ liệu, E có hậu quả mới hoặc ước lượng E tăng |
| Theo dõi sau sửa | Ghi phiên bản đã nhận sửa, số người dùng trình đọc màn hình có thao tác lưu và tỷ lệ không lưu được trên chính nhóm đó; không chỉ dùng tỷ lệ lưu chung |
| Điều kiện đóng | Đạt bộ tiêu chí dưới đây, có hồ sơ kiểm chứng và kết quả theo dõi theo khoảng quan sát đã được nhóm chốt trước triển khai; chưa đủ dữ kiện thì giữ trạng thái theo dõi |

**Bộ tiêu chí chấp nhận cho E, dạng Given–When–Then:**

1. **Given** phiên bản chứa bản sửa và một tổ hợp nền tảng, trình đọc màn hình thuộc ma trận hỗ trợ đã thống nhất, **When** người kiểm chứng nhập nội dung rồi thực hiện Lưu bằng công nghệ hỗ trợ, **Then** họ nhận biết được kết quả lưu và mở lại đúng nội dung, không cần người khác làm hộ. Áp dụng với mọi tổ hợp trong ma trận kiểm chứng, không suy từ một thiết bị sang tất cả.
2. **Given** bộ kiểm tra hồi quy của luồng tạo, sửa và lưu trên cùng phiên bản, **When** QA thực hiện với và không dùng công nghệ hỗ trợ, **Then** hành vi kỳ vọng đều đạt, không có lỗi nghiêm trọng mới chưa được xử lý; kết quả và môi trường được lưu trong hồ sơ.
3. **Given** đang quan sát sau triển khai, **When** xuất hiện báo cáo cùng biểu hiện chưa được giải thích hoặc chưa đủ lượng quan sát đã thống nhất, **Then** không đóng E; chủ sở hữu xem lại phạm vi và người có thẩm quyền đánh giá việc tiếp tục mở rộng phát hành. Việc đã phát hành không tự thỏa điều kiện nghiệm thu.

**Ba lựa chọn thiết kế quyết định:**

- **Tách cổng rủi ro khỏi so sánh hiệu suất:** A được giảm thiểu trước; 60 giờ/tuần của B không bù trừ được mất dữ liệu đang tiếp diễn. Nhờ vậy mục tiêu tăng trưởng không che khuất giới hạn rủi ro.
- **Dùng đúng nhóm và chất lượng cách tạm:** E được xem trên 60 người liên quan và khả năng hoàn thành việc lưu, không trên tổng lượng truy cập. Cách ưu tiên rào cản theo tác động có thể tham khảo [W3C WAI: Web Accessibility First Aid](https://www.w3.org/WAI/planning/interim-repairs/); không diễn giải hướng dẫn ưu tiên thành cho phép bỏ vĩnh viễn các rào cản còn lại.
- **Giữ khoảng bất định và ngân sách xác minh:** B được điều tra thay vì hứa sửa trong 3 ngày khi ước lượng vẫn là 3–6; 1 ngày dự phòng không bị dùng hết cho D chỉ vì D dễ sửa. Hồ sơ E gắn triển khai với bằng chứng, không đồng nhất phát hành và hết tác động.

**Nhánh ngoại lệ:** Nếu giảm thiểu A không có hiệu quả, người điều phối sự cố cùng nhóm đánh giá lại nguồn lực ngay, có thể hoãn C và điều tra B; không tự động lấy hết phần E nếu việc đó tiếp tục chặn người dùng. Nếu E tăng từ 2 lên 4 ngày công, kế hoạch dự kiến thành `1 + 4 + 1 + 1 + 1 = 8` ngày công, vượt năng lực 6 ngày công. Nhóm phải chốt lại thứ tự, phạm vi hoặc nguồn lực hợp lệ trước khi cam kết; không tự đổi ước lượng về 2 để giữ lịch. Từng thay đổi được ghi vào hồ sơ và có chủ sở hữu cập nhật.

## 10. Tổ chức buổi phân loại lỗi để ra được quyết định

Một buổi phân loại không cần mọi người tranh luận từng phiếu từ đầu. Người điều phối chuẩn bị dữ kiện và dẫn qua các bước:

1. **Nhận diện:** Đây có phải lỗi riêng, báo cáo trùng, yêu cầu tính năng hay nghi vấn chưa xác minh?
2. **Kiểm tra rủi ro:** Có cần chuyển quy trình sự cố hoặc chuyên gia ngay không?
3. **Làm rõ tác động:** Ai bị ảnh hưởng, làm việc gì, hậu quả và cách tạm ra sao?
4. **Đánh giá:** Gán severity, đề xuất priority và ghi độ tin cậy của dữ kiện.
5. **So sánh:** Trong cùng mức, cân nhắc mục tiêu, chi phí chờ, công sức, phụ thuộc và rủi ro thay đổi.
6. **Chốt:** Làm gì, chưa làm gì, ai phụ trách, khi nào xem lại, điều kiện nào khiến quyết định thay đổi?

### Vai trò cần rõ

- **PM:** Làm rõ giá trị bị mất, mục tiêu, các lựa chọn đánh đổi và tác động lên lộ trình.
- **Kỹ thuật:** Đánh giá nguyên nhân khả dĩ, công sức, phụ thuộc, rủi ro bản sửa và biện pháp giảm thiểu.
- **QA hoặc người kiểm chứng chất lượng:** Củng cố bằng chứng, kiểm tra hành vi kỳ vọng và thiết kế xác minh hồi quy phù hợp.
- **Hỗ trợ khách hàng:** Tổng hợp tình huống thực tế, giới hạn của cách tạm và các câu hỏi người dùng đang gặp.
- **Thiết kế, chuyên gia tiếp cận, dữ liệu hoặc nhóm rủi ro:** Tham gia khi vấn đề cần chuyên môn tương ứng.

Cần một người chịu trách nhiệm cuối cùng cho quyết định ưu tiên theo cơ chế của tổ chức. Đối với sự cố, người điều phối sự cố có thể có quyền điều hành riêng; không mặc định PM là người phê duyệt mọi thao tác kỹ thuật.

### Xử lý bất đồng

Nếu hai bên khác ý, tách bất đồng thành loại cụ thể:

- Khác dữ kiện: đo hoặc kiểm tra điều gì để giải quyết?
- Khác cách đánh giá hậu quả: có thể mô tả bằng tình huống người dùng cụ thể hơn không?
- Khác mục tiêu: ai có quyền chốt đánh đổi?
- Khác ước lượng: khoảng nào hợp lý, có thể điều tra ngắn trước không?

Không giải quyết bằng người nói to nhất hoặc một cuộc bỏ phiếu thiếu dữ kiện. Khi chưa thể chốt thứ tự dài hạn, vẫn có thể quyết định bước ngắn hạn để giảm rủi ro hoặc bổ sung bằng chứng.

## 11. Lưu quyết định và đặt điều kiện xem lại

Một phiếu được ưu tiên nên để lại dấu vết đủ ngắn để người đến sau hiểu vì sao.

```text
Mã lỗi / tên ngắn:
Công việc người dùng bị ảnh hưởng:
Kỳ vọng / thực tế:
Nhóm và phạm vi, mẫu số, khoảng quan sát:
Hậu quả và khả năng phục hồi:
Cách tạm, giới hạn của cách tạm:
Bằng chứng đã xác minh / điều chưa rõ:
Severity / priority theo quy ước của nhóm:
Liên hệ với lời hứa hoặc mục tiêu sản phẩm:
Quyết định và việc bị hoãn:
Chủ sở hữu điều phối / quyết định kỹ thuật / xác minh:
Mốc cập nhật tiếp theo:
Điều kiện tăng hoặc giảm ưu tiên:
Tiêu chí xác minh và đóng lỗi:
```

Điều kiện xem lại nên gắn với sự kiện có ý nghĩa, ví dụ:

- Có dấu hiệu mất dữ liệu hoặc sai kết quả mà trước đây chưa thấy.
- Cách tạm không còn dùng được với nhóm bị ảnh hưởng.
- Tỷ lệ tác động vượt ngưỡng đã thống nhất trên đúng mẫu số.
- Bản phát hành sắp mở rộng sang nhóm chưa được đánh giá.
- Cam kết hoặc nhu cầu sử dụng thay đổi, làm chi phí chờ tăng lên.
- Ước lượng sửa thay đổi đủ lớn để kế hoạch hiện tại không còn khả thi.

Đối với lỗi đang hoãn, ghi ngày xem lại và người chịu trách nhiệm. Không dùng “để backlog” như một quyết định vô thời hạn. Cũng không đóng chỉ vì phiếu cũ; cần xác minh lỗi không còn áp dụng, đã được thay thế hoặc tổ chức thực sự chấp nhận tác động theo đúng thẩm quyền.

### Mẫu cập nhật nội bộ ngắn

> A được xử lý theo luồng sự cố vì đã xác minh có mất nội dung; phạm vi vẫn đang được điều tra. E được ưu tiên tiếp theo vì một nhóm người dùng không thể lưu công việc và không có cách tạm phù hợp. C dự kiến được xử lý trong phần nguồn lực còn lại; B được dành thời gian điều tra trước khi chốt lịch sửa. Kế hoạch tăng kích hoạt vì vậy bị điều chỉnh. Chủ sở hữu sẽ cập nhật sau mốc xác minh giảm thiểu A; chưa có cam kết thời điểm sửa tận gốc A.

Thông báo cho người dùng cần được điều chỉnh theo thông tin đã xác minh và quy trình phê duyệt. Không hứa “đã an toàn” hoặc “không ai bị ảnh hưởng thêm” nếu chưa có bằng chứng.

## 12. Đo sau bản sửa và chỉ đóng khi đủ bằng chứng

“Đã gộp mã” hay “đã phát hành” là trạng thái triển khai, chưa đủ để kết luận tác động đã hết.

Trước khi sửa, nhóm thống nhất:

- Hành vi đúng ở kịch bản từng gây lỗi.
- Nhóm và hành trình cần kiểm tra, bao gồm nhóm nhỏ từng bị chặn.
- Chỉ số tác động và mẫu số sẽ theo dõi.
- Khoảng quan sát hoặc lượng mẫu tối thiểu phù hợp với tần suất sử dụng.
- Các chỉ số bảo vệ không được xấu đi, chẳng hạn tỷ lệ lưu thành công, độ chính xác kết quả hoặc hiệu quả ở một nhóm người dùng khác.
- Ai quyết định tiếp tục triển khai, hạn chế triển khai hoặc đánh giá phương án khôi phục khi có tác động mới.

Sau đó kiểm tra ba lớp:

1. **Hành vi:** Kịch bản lỗi có hoạt động đúng không, các luồng liên quan có bị ảnh hưởng không?
2. **Tác động thực tế:** Tỷ lệ gặp vấn đề trong nhóm đã nhận bản sửa có giảm không, cách tạm còn cần thiết không?
3. **Phần hậu quả còn lại:** Nội dung hoặc kết quả trước đây bị sai đã được xử lý đến đâu, còn việc hỗ trợ hay phục hồi nào chưa xong?

Với E trong tình huống, không chỉ nhìn tỷ lệ lưu chung của tất cả người dùng. Cần kiểm tra thao tác lưu bằng công nghệ hỗ trợ liên quan và quan sát đúng nhóm đã gặp lỗi. Với A, giảm số báo cáo mới chưa chứng minh dữ liệu cũ đã được phục hồi.

Khi so sánh trước và sau, ghi nhận nhóm nào đã nhận bản sửa, thay đổi lượng sử dụng và các thay đổi sản phẩm diễn ra cùng lúc. Không quy toàn bộ cải thiện tỷ lệ kích hoạt cho bản sửa B nếu cùng thời điểm có chiến dịch thu hút người dùng khác hoặc thay đổi hướng dẫn. Trong trường hợp lỗi gây hại, không cần cố tình giữ một nhóm tiếp tục chịu lỗi chỉ để tạo phép thử đối chứng.

Có thể đóng phần sửa khi tiêu chí đã đạt và bằng chứng được lưu. Nếu còn hậu quả chưa xử lý hoặc việc phòng ngừa tái diễn, phải có đầu việc riêng với chủ sở hữu rõ ràng; không để chúng biến mất khi phiếu chính đóng.

## 13. Lỗi thường gặp và cách sửa

| Sai lầm | Hậu quả | Cách điều chỉnh |
|---|---|---|
| Xếp theo số phiếu hỗ trợ | Nhóm ít báo lỗi hoặc thiếu kênh phản hồi bị bỏ sót | Thay “18 phiếu nên thấp” bằng “18/60 người được quan sát không lưu được”; ghi nguồn mẫu và đối chiếu quan sát sử dụng |
| Xếp theo người báo hoặc khách hàng lớn nhất | Ưu tiên biến thành đàm phán quyền lực | Ghi công việc bị chặn và cam kết cụ thể trong cùng mẫu hồ sơ như mọi khách hàng; để đúng người có quyền chốt đánh đổi |
| Cứ lỗi kỹ thuật phức tạp là nghiêm trọng | Độ khó triển khai thay thế tác động người dùng | Tách cột hậu quả khỏi cột ngày công; không gán P1 chỉ vì “cần sửa nhiều thành phần” |
| Cứ sửa nhanh là làm trước | Lỗi dễ chiếm hết nguồn lực, lỗi quan trọng kéo dài | Kiểm tra cổng rủi ro trước: không đưa D lên trước A vì D chỉ cần 0,5 ngày công; ghi rõ D bị hoãn |
| Nhân mọi thứ thành một điểm duy nhất | Rủi ro quan trọng bị che bởi các giả định tùy ý | Ghi kết luận qua cổng rủi ro riêng; giữ B là 3–6 ngày công thay vì che bất định bằng một điểm trung bình |
| Hạ ưu tiên vì chưa tái hiện được | Bỏ qua lỗi gián đoạn hoặc chỉ xảy ra với nhóm đặc thù | Ghi “chưa xác minh”, giao người điều tra trong giới hạn thời gian và đặt mốc cập nhật; vẫn chuyển đánh giá khẩn khi hậu quả tiềm tàng lớn |
| Coi bản sửa đã phát hành là xong | Lỗi còn ở phiên bản cũ hoặc hậu quả chưa được xử lý | Tách trạng thái “đã triển khai” và “đã xác minh”; kiểm tra đúng nhóm nhận sửa và giữ đầu việc phục hồi còn mở |
| Mọi thứ đều là P1 | Mất ý nghĩa thứ tự, quá tải và khó cam kết | Đối chiếu từng lỗi với công việc bị chặn và cách tạm; chốt thứ tự trong cùng mức, chủ sở hữu và việc phải hoãn |

Nếu cùng loại lỗi liên tục quay lại, PM nên cùng nhóm xem xét vấn đề hệ thống: yêu cầu chưa rõ, thiếu quan sát, tiêu chí ra mắt yếu hoặc hành trình quá phức tạp. Việc ưu tiên từng phiếu không thay thế việc đầu tư vào chất lượng dài hạn.

## 14. Bài thực hành

Các bài độc lập với nhau; không cộng số người dùng hay ngân sách giữa các bài. Mọi số liệu là giả định để luyện quyết định, không phải kết quả của sản phẩm thật.

### Bài 1. Lập bảng ưu tiên từ tác động cụ thể

Trong bảy ngày, lỗi L khiến 20/100 người dùng đủ điều kiện phải nhập lại một trường khi tạo lịch; đường đi thay thế đã được kiểm chứng, không mất dữ liệu hay bị chặn hoàn toàn. Lỗi M khiến 1.000 người thấy màu biểu tượng lệch nhẹ nhưng vẫn đọc và thao tác đúng. Mục tiêu hiện tại là tăng số lịch được tạo thành công; hai lỗi đều cần 1 ngày công, chưa có tín hiệu vượt cổng rủi ro.

**Đầu ra:** Bảng hai dòng ghi hậu quả, priority đề xuất theo quy ước minh họa trong bài và lý do xếp trước/sau. Nêu một dữ kiện mới có thể đảo quyết định, không chỉ viện dẫn số người nhìn thấy.

### Bài 2. Sửa mẫu số và tính chi phí thời gian

Trong một tuần, hệ thống ghi 120 sự kiện xuất báo cáo thất bại từ 30 người dùng duy nhất. Có 300 người dùng duy nhất thực hiện xuất báo cáo trong tuần đó. Nghiên cứu cho thấy mỗi người bị ảnh hưởng mất thêm tổng cộng 6 phút trong cả tuần, đã bao gồm thử lại. Đầu ra cuối cùng vẫn đúng và có cách tạm được kiểm chứng.

**Đầu ra:** Tính tỷ lệ người dùng bị ảnh hưởng và tổng giờ mất thêm/tuần; giải thích vì sao không lấy `120/300` làm tỷ lệ người dùng và không nhân thêm số lần thử lại. Nêu một giới hạn của kết quả khi dùng để ưu tiên.

### Bài 3. Kiểm tra một cách tạm không phù hợp

Trong nhóm 40 người dùng chỉ điều hướng bằng bàn phím được quan sát, 12 người không thể gửi biểu mẫu yêu cầu hỗ trợ. Gợi ý duy nhất hiện có là “dùng chuột để nhấn Gửi”; chưa có cách thay thế phù hợp với nhóm này. Nhóm dự kiến mở rộng bản cập nhật sang nhiều tài khoản hơn vào ngày mai; chưa có dữ kiện về hậu quả khác.

**Đầu ra:** Viết đề xuất xử lý tối đa sáu câu gồm đánh giá cách tạm, priority tạm thời, người cần tham gia và quyết định cần xem lại trước khi mở rộng phát hành. Viết thêm một tiêu chí Given–When–Then để xác minh công việc của nhóm bị chặn, không suy rộng tỷ lệ của mẫu sang toàn bộ người dùng.

### Bài 4. Phân loại phòng vệ khi bằng chứng còn yếu

Hai người dùng báo rằng thông báo của họ có tên công việc không thuộc nhóm mình. Chưa xác minh đó là nội dung mẫu, lỗi hiển thị hay dữ liệu của nhóm khác. Chưa biết phạm vi; không có dữ kiện cho thấy có thể kết luận “đã an toàn”. PM có thể tổ chức một vòng đánh giá ban đầu trong 45 phút nhưng không có thẩm quyền truy cập nội dung riêng tư của các nhóm.

**Đầu ra:** Soạn hồ sơ quyết định ngắn với năm trường: điều đã biết/chưa biết, hành động đầu tiên và chủ sở hữu, bằng chứng tối thiểu qua kênh phù hợp, nội dung cập nhật nội bộ, mốc xem lại. Không yêu cầu tự thử truy cập nhóm khác, sao chép nội dung riêng tư hoặc tự thực hiện thay đổi hệ thống; không buộc gán P0 khi chưa đánh giá.

### Bài 5. Tổng hợp ưu tiên và lập kế hoạch có giới hạn

Bạn quản lý một công cụ cộng tác. Mục tiêu tháng này là cải thiện tỷ lệ tạo dự án đầu tiên. Có ba lỗi mới; các số liệu sau là giả định độc lập với tình huống “Bảng Việc”:

| Mã | Tình huống | Công sức ước lượng |
|---|---|---:|
| X | 30/100 người dùng điều hướng bằng bàn phím được quan sát không thể gửi biểu mẫu tạo dự án. Chưa có cách tạm chấp nhận được cho nhóm này. | 2 ngày công |
| Y | 600/3.000 người dùng tạo dự án trong tuần phải thao tác lại; mỗi người bị ảnh hưởng mất thêm trung bình 3 phút trong tuần. Có hướng dẫn tạm đã được kiểm chứng. Không thấy sai dữ liệu. | 1 ngày công |
| Z | 2.000 người dùng thấy biểu tượng chưa nhất quán, nhưng vẫn hiểu đúng chức năng và hoàn thành tác vụ. | 0,5 ngày công |

Nhóm có 3 ngày công cho các việc trên sau khi đã trừ phần vận hành thường lệ. Giả sử các ước lượng bao gồm kiểm thử và xác minh, không có phụ thuộc chặn. Chưa có dữ kiện về các loại rủi ro khác.

Hãy tự trả lời trước khi xem phần gợi ý:

1. Mẫu số nào cần dùng khi mô tả X? Vì sao không dùng toàn bộ người dùng hoạt động?
2. Bạn đề xuất thứ tự nào và cần xác minh thêm điều gì trước khi chốt nhãn cuối cùng?
3. Y tạo ra bao nhiêu giờ mất thêm mỗi tuần? Con số đó có đủ để vượt X không?
4. Phân bổ 3 ngày công thế nào? Việc nào bị hoãn?
5. Viết hai điều kiện khiến nhóm phải xem lại kế hoạch và hai loại bằng chứng trước khi đóng X.

<details>
<summary>Đáp án gợi ý cho 5 bài thực hành</summary>

### Bài 1

| Lỗi | Hậu quả và ưu tiên đề xuất | Quyết định |
|---|---|---|
| L | Phải thao tác lại, còn cách tạm hợp lý; P2 | Xếp trước M vì cản hiệu quả tạo lịch và liên quan trực tiếp mục tiêu hiện tại |
| M | Khác biệt hình thức không chặn tác vụ; P3 | Hoãn và đặt mốc xem lại thay vì lấy số người nhìn thấy làm bằng chứng nghiêm trọng |

Ví dụ dữ kiện làm đổi quyết định: xác minh màu của M thực ra khiến một nhóm không phân biệt được trạng thái lịch và đặt lịch sai. Khi đó phải đánh giá lại hậu quả và cổng rủi ro, không giữ P3 chỉ vì tên phiếu là “màu biểu tượng”.

### Bài 2

- Tỷ lệ người dùng bị ảnh hưởng là `30/300 = 10%` trên những người đã xuất báo cáo trong tuần.
- Tổng thời gian mất thêm là `30 × 6 ÷ 60 = 3 giờ/tuần`.
- `120/300 = 40%` trộn số sự kiện với số người dùng; không thể diễn giải thành tỷ lệ người dùng bị ảnh hưởng. Sáu phút đã là tổng trên mỗi người trong tuần, nên nhân thêm số lần thử lại sẽ đếm trùng.
- Kết quả chỉ lượng hóa thời gian theo mẫu và cách đo đã nêu; chưa đo mất niềm tin, công sức sửa hay thay đổi lượng sử dụng. Nó không tự chứng minh lỗi này đáng làm trước một lỗi chặn hoàn toàn tác vụ.

### Bài 3

Cách tạm dùng chuột không giải quyết được việc người chỉ dùng bàn phím bị chặn. Đề xuất P1 tạm thời theo quy ước bài học và chuyển đánh giá khẩn trước kế hoạch mở rộng, thay vì chỉ tính 12 người trên toàn bộ tài khoản. PM làm rõ đánh đổi; QA, thiết kế tiếp cận và người phụ trách kỹ thuật xác minh phạm vi, khả năng khắc phục và rủi ro phát hành. Người có thẩm quyền quyết định có hoãn mở rộng hay dùng phương án giảm thiểu đã được kiểm chứng; PM không tự thay đổi hệ thống. Tỷ lệ `12/40 = 30%` chỉ mô tả nhóm được quan sát, không phải toàn bộ người dùng bàn phím.

Tiêu chí: **Given** phiên bản đã sửa và cấu hình bàn phím thuộc phạm vi hỗ trợ đã thống nhất, **When** người kiểm chứng hoàn thành rồi gửi biểu mẫu chỉ bằng bàn phím, **Then** yêu cầu được lưu một lần, kết quả gửi nhận biết được và không cần chuyển sang chuột. Tiêu chí đo hoàn thành công việc chứ không chỉ việc nút Gửi có nhận focus.

### Bài 4

| Trường | Phương án gợi ý |
|---|---|
| Đã biết/chưa biết | Có hai báo cáo, chưa xác minh nguồn nội dung hay phạm vi; không đồng nhất số báo cáo với toàn bộ số người bị ảnh hưởng |
| Hành động và chủ sở hữu | Chuyển ngay người phụ trách sự cố hoặc quyền riêng tư phù hợp để đánh giá; PM điều phối tác động sản phẩm, không chờ đủ thống kê và không tự kết luận P0 |
| Bằng chứng tối thiểu | Ghi mã báo cáo nội bộ, thời điểm, phiên bản và mô tả đã lược bỏ nội dung riêng tư; bằng chứng nhạy cảm chỉ do người có quyền xử lý qua kênh hạn chế, không dán vào backlog chung |
| Cập nhật nội bộ | “Đã nhận hai báo cáo về thông báo có nội dung chưa xác định nguồn. Người phụ trách đang đánh giá phạm vi và biện pháp giảm thiểu; chưa có kết luận về dữ liệu bị ảnh hưởng.” |
| Mốc xem lại | Kết thúc vòng đánh giá 45 phút hoặc ngay khi có bằng chứng tác động mới; nếu chưa rõ thì cập nhật điều chưa biết, chủ sở hữu và mốc tiếp theo, không tự đóng |

Phương án ưu tiên làm rõ nguy cơ lớn bằng đúng người và đúng quyền. Nó không yêu cầu người báo chứng minh vấn đề bằng cách truy cập dữ liệu khác và không hứa sửa tận gốc trong 45 phút.

### Bài 5

1. X ảnh hưởng 30% nhóm 100 người dùng điều hướng bằng bàn phím được quan sát. Cần kiểm tra nguồn mẫu và phạm vi thực tế, không suy ra tỷ lệ cho mọi người dùng. Trở ngại là không hoàn thành được công việc cốt lõi và chưa có cách tạm phù hợp.
2. Với dữ kiện đã cho, ưu tiên khôi phục khả năng thực hiện tác vụ của X trước, sau đó Y, rồi Z. Theo bảng minh họa trong bài, X phù hợp đề xuất P1, Y là P2, Z là P3. Vẫn cần kiểm tra có hậu quả hoặc dấu hiệu rủi ro chưa được báo cáo không và áp dụng quy ước chính thức của tổ chức.
3. Y có `3.000 × 0,20 × 3 ÷ 60 = 30 giờ mất thêm/tuần`. Đây là thông tin hữu ích để xếp trong nhóm lỗi hiệu quả sử dụng, nhưng không làm biến mất việc X chặn hoàn toàn một nhóm người dùng.
4. Một phương án là dùng 2 ngày công cho X và 1 ngày công cho Y; hoãn Z. Phương án này có điều kiện vì ước lượng và tác động có thể thay đổi, không phải lời hứa vô điều kiện.
5. Điều kiện xem lại có thể là phát hiện sai dữ liệu hoặc cách tạm của Y không còn hiệu quả; hoặc công sức X tăng làm tổng vượt 3 ngày công. Bằng chứng đóng X cần có kiểm tra hoàn thành biểu mẫu bằng bàn phím và quan sát kết quả trong nhóm đã nhận bản sửa, kèm kiểm tra các luồng liên quan không bị hỏng.

</details>

## 15. Câu hỏi tự kiểm tra

1. Một lỗi giữ nguyên severity nhưng tăng priority trong trường hợp nào?
2. Vì sao báo cáo ít và chưa chắc chắn không đủ để kết luận rủi ro thấp?
3. Hai ngày công sửa có đồng nghĩa người dùng nhận được bản sửa sau hai ngày lịch không? Vì sao?
4. Không còn phiếu hỗ trợ mới sau phát hành đã đủ để đóng lỗi chưa?
5. Vì sao cần theo dõi kết quả của chính nhóm từng bị chặn và cả chỉ số bảo vệ, thay vì chỉ tỷ lệ thành công chung?
6. Vì sao “giờ người dùng tiết kiệm được trên ngày công sửa” không phải ROI tài chính?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. Khi chi phí chờ tăng mà hậu quả mỗi lần gặp không đổi. Ví dụ kỳ báo cáo bắt buộc đã gần đến làm một lỗi xuất báo cáo cần được làm sớm hơn; severity chỉ đổi nếu đánh giá hậu quả thực sự đổi.
2. Số báo cáo phụ thuộc khả năng phát hiện, kênh phản hồi và quy mô nhóm. Khi hậu quả tiềm tàng lớn, thiếu bằng chứng cần làm tăng ưu tiên điều tra phù hợp, không tự biến thành bằng chứng không có rủi ro.
3. Không. Ngày công đo lượng công sức, còn ngày lịch phụ thuộc người phù hợp, phụ thuộc công việc, khả năng làm song song và thời gian chờ phát hành; cần nêu riêng hai loại ước lượng.
4. Chưa. Người dùng có thể chưa nhận bản sửa, đã bỏ cuộc hoặc chưa dùng lại chức năng; cần bằng chứng hành vi, tác động trên nhóm nhận sửa và quản lý hậu quả còn lại theo tiêu chí đã chốt.
5. Tỷ lệ chung có thể tăng trong khi nhóm nhỏ vẫn không hoàn thành công việc, hoặc bản sửa làm xấu một luồng khác. Phân đoạn đúng và kiểm tra chỉ số bảo vệ giúp tránh che khuất hai tình huống đó.
6. Tử số là giờ người dùng, mẫu số là công sức của nhóm; chưa quy đổi thành lợi ích tiền, chi phí tiền hay thời gian hưởng lợi. Đây chỉ là một tín hiệu so sánh trong phạm vi phù hợp sau cổng rủi ro.

</details>

## 16. Checklist nghiệm thu

- [ ] Hồ sơ ghi công việc người dùng, hành vi kỳ vọng và sai lệch thực tế, không chỉ tên thành phần bị lỗi.
- [ ] Phạm vi có mẫu số, đơn vị người dùng hoặc tác vụ và khoảng quan sát nhất quán; không dùng số sự kiện thay số người.
- [ ] Tách rõ dữ kiện đã xác minh, ước lượng và điều chưa biết; có người phụ trách việc cần làm rõ.
- [ ] Đã kiểm tra cổng rủi ro và chuyển đúng người khi có tín hiệu nghiêm trọng, kể cả lúc phạm vi còn chưa rõ.
- [ ] Cách tạm được kiểm chứng với chính nhóm bị ảnh hưởng và không yêu cầu họ chịu rủi ro hoặc cản trở không chấp nhận được.
- [ ] Severity, priority và lý do liên hệ mục tiêu được ghi riêng theo quy ước chung; không dùng điểm tổng để hạ một nguy cơ qua cổng khẩn.
- [ ] Phân bổ nguồn lực tính cả xác minh, phụ thuộc và dự phòng; tổng không vượt năng lực đã biết, có nêu việc bị hoãn.
- [ ] Quyết định có chủ sở hữu, mốc xem lại và ít nhất một điều kiện thay đổi ưu tiên phù hợp lỗi đó.
- [ ] Tiêu chí chấp nhận kiểm tra hoàn thành công việc ở nhóm từng bị chặn và có kiểm tra hồi quy cho các luồng liên quan.
- [ ] Kế hoạch theo dõi nêu nhóm nhận bản sửa, mẫu số, khoảng quan sát hoặc lượng mẫu cần có; không đóng chỉ vì đã phát hành.
- [ ] Hậu quả chưa giải quyết và việc phòng ngừa tái diễn có đầu việc riêng, chủ sở hữu và trạng thái, không biến mất khi đóng phần sửa.
- [ ] Phiếu và cập nhật được lược bỏ dữ liệu nhạy cảm; bằng chứng riêng tư và thông báo bên ngoài đi đúng kênh, đúng thẩm quyền.

## 17. Ghi nhớ để áp dụng

Ưu tiên lỗi bắt đầu bằng hậu quả người dùng, không bắt đầu bằng số phiếu hay độ dễ sửa. Kiểm tra cổng rủi ro trước; sau đó mới so sánh mục tiêu, chi phí chờ, công sức và rủi ro thay đổi giữa những việc phù hợp để đặt lên cùng bàn cân.

Một quyết định tốt có thể giải thích được bằng năm câu: **Ai đang bị ảnh hưởng? Công việc nào bị cản? Vì sao làm lúc này? Việc gì phải chờ? Bằng chứng nào cho thấy tác động đã được xử lý?** Khi dữ kiện thay đổi, cập nhật quyết định và lộ trình thay vì bảo vệ thứ tự cũ bằng mọi giá.

## 18. Tài liệu tham khảo

- [Atlassian — Understanding incident severity levels](https://www.atlassian.com/incident-management/kpis/severity-levels/)
  - Tra cứu cách phân biệt mức hậu quả và độ khẩn, cùng ví dụ định nghĩa thang severity; không xem nhãn của một tổ chức là chuẩn áp dụng chung.
- [Google SRE Workbook — Example Error Budget Policy](https://sre.google/workbook/error-budget-policy/)
  - Tham khảo chính sách thỏa thuận trước để phân bổ nguồn lực giữa độ tin cậy và phát triển tính năng khi mục tiêu dịch vụ không đạt.
- [W3C WAI — Web Accessibility First Aid: Approaches for Interim Repairs](https://www.w3.org/WAI/planning/interim-repairs/)
  - Tra cứu xác định phạm vi sửa, ưu tiên rào cản tác động lớn và tổ chức khắc phục khả năng tiếp cận; kế hoạch tạm thời không thay thế xử lý đầy đủ.
