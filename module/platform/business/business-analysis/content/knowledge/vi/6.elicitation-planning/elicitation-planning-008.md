# Nhận diện thiên lệch chọn mẫu, dẫn dắt câu hỏi và áp lực nhóm

Một kết quả khảo sát có thể được tổng hợp đúng từ các câu trả lời nhưng vẫn không phản ánh đúng nhu cầu. Nhóm có thể chỉ gặp người dễ tiếp cận, đặt câu khiến người tham gia nghiêng về một đáp án hoặc tổ chức buổi làm việc khiến họ khó nêu trải nghiệm khác với ý kiến số đông.

BA cần kiểm tra cả **ai được nghe**, **câu hỏi được đặt thế nào** và **điều kiện trả lời có ảnh hưởng gì**. Trong module BUSINESS_ANALYSIS, việc này giúp đầu vào của BPMN, DMN, đặc tả, nghiệm thu, đối soát SQL và đánh giá giá trị không dựa trên sự đồng thuận hoặc tỷ lệ được diễn giải quá mức.

Sau bài học, bạn có thể:

- Phát hiện nguy cơ thiên lệch trong tuyển người, câu hỏi và điều phối.
- Viết lại câu hỏi trung tính và tách các khái niệm bị gộp.
- Giảm áp lực nhóm, phân biệt quyền quyết định với bằng chứng về trải nghiệm.
- Báo cáo kết quả đúng phạm vi và thiết kế cách kiểm tra bổ sung.

## 1. Thiên lệch khác với sai số ngẫu nhiên

Trong bài này, **thiên lệch** là xu hướng làm kết quả nghiêng có hệ thống do cách chọn, hỏi, tương tác, ghi nhận hoặc diễn giải. Chẳng hạn, chỉ chọn người dùng thành thạo có thể bỏ sót khó khăn của người ít dùng.

Một tập trả lời nhỏ cũng có thể khác tập đích do biến động ngẫu nhiên. Hai vấn đề không giống nhau. Tăng số người trong cùng một cách tuyển thiếu ca làm việc vẫn có thể bỏ sót ca đó; tăng số phản hồi cho một câu dẫn dắt cũng chưa sửa được ý nghĩa câu trả lời.

Không phải có nguy cơ thiên lệch thì mọi thông tin đều vô dụng. Cần biết nguy cơ nằm ở đâu, ảnh hưởng kết luận nào và bằng chứng nào có thể kiểm tra lại. Không tự suy ra chiều hoặc mức sai lệch khi chưa có cơ sở.

## 2. Thiên lệch chọn mẫu: ai được hỏi và ai bị thiếu?

### 2.1. Các điểm phát sinh

| Điểm phát sinh | Ví dụ | Câu hỏi kiểm tra |
|---|---|---|
| Xác định tập cần hiểu | Chỉ tính người trực tiếp nhập, bỏ người dùng báo cáo | Ai còn phụ thuộc vào kết quả hoặc chịu tác động? |
| Khung danh sách | Danh sách chỉ có tài khoản hoạt động thường xuyên | Người ít dùng, ngừng dùng hoặc dùng gián tiếp có bị thiếu không? |
| Chọn người | Chỉ gặp người được quản lý đánh giá thành thạo | Tiêu chí này có bỏ trải nghiệm quan trọng không? |
| Khả năng tiếp cận | Chỉ mời ca trùng lịch dự án | Nhóm khác có kênh hoặc thời điểm tham gia được không? |
| Tự nguyện và không phản hồi | Người có trải nghiệm nổi bật trả lời nhiều, một nhóm ít trả lời | Mẫu đạt được khác mẫu dự kiến ra sao? |
| Chọn trường hợp | Chỉ xem phiếu đã hoàn tất thuận lợi | Hồ sơ thiếu, bị trả lại hoặc còn chờ ở đâu? |

Thiên lệch không nhất thiết do cố ý. Cách tổ chức thuận tiện có thể làm một nhóm không có cơ hội cung cấp thông tin.

### 2.2. Dấu hiệu thường gặp

- Mọi người tham gia có cùng vai trò, ca, mức kinh nghiệm hoặc nguồn giới thiệu.
- Tổng số đã đủ kế hoạch nhưng một nhóm quan trọng chưa có ai.
- Số người trả lời cao được dùng thay cho lý do chọn mẫu.
- Tỷ lệ trong vài cuộc phỏng vấn được gọi là tỷ lệ của toàn tổ chức.
- Chỉ những người đã hoàn tất nhiệm vụ được hỏi mức dễ sử dụng.
- Người không phản hồi bị xem là không có nhu cầu hoặc đã đồng ý.

Các dấu hiệu cần dẫn đến kiểm tra thiết kế, không tự chứng minh người ngoài mẫu chắc chắn có ý kiến ngược lại.

### 2.3. Cách giảm ảnh hưởng

Xác định tập đích và những khác biệt công việc có thể ảnh hưởng câu trả lời; kiểm tra khung mẫu; chọn người theo câu hỏi; theo dõi mẫu đạt được theo nhóm; điều chỉnh lịch/kênh; nêu phần chưa bao phủ.

Nếu mục tiêu định tính là tìm nhu cầu và ngoại lệ, có thể chủ động chọn trường hợp đa dạng. Phải nêu đây là lựa chọn cho khám phá, chưa là cơ sở ước lượng tỷ lệ toàn bộ. Nếu cần ước lượng định lượng, cách chọn và phân tích phải phù hợp mục tiêu đó.

Không dùng một người từ nhóm thiếu chỉ để đánh dấu đã có đại diện rồi mặc định đã hiểu đủ. Cần đánh giá chất lượng thông tin và những khác biệt còn ảnh hưởng quyết định.

## 3. Dẫn dắt câu hỏi: đáp án bị gợi ý trước khi người tham gia trả lời

### 3.1. Những kiểu câu hỏi làm nghiêng câu trả lời

| Vấn đề | Câu hỏi chưa phù hợp | Vì sao khó diễn giải? |
|---|---|---|
| Gợi đáp án mong muốn | “Tự động giao phiếu sẽ tiện hơn nhiều, đúng không?” | Đã nêu kết luận tích cực và mời đồng ý |
| Giả định chưa kiểm chứng | “Vì sao anh/chị hay quên chứng từ?” | Mặc định có quên và quy nguyên nhân cho người dùng |
| Gộp hai nội dung | “Quy trình có nhanh và rõ không?” | Người nhận có thể đánh giá hai ý khác nhau |
| Buộc chọn không đầy đủ | “Anh/chị thích giao ngay hay duyệt hai cấp?” | Bỏ phương án khác, không có trường hợp chưa đủ thông tin |
| Từ ngữ mơ hồ | “Hệ thống có thường xử lý chậm không?” | “Thường” và “chậm” có thể khác nghĩa giữa người trả lời |
| Khung thời gian thiếu | “Anh/chị mất bao lâu để gửi phiếu?” | Không biết đang hỏi lần nào hoặc khoảng nào |
| Khẳng định của người có quyền | “Giám đốc đã đồng ý cách mới; anh/chị thấy tốt chứ?” | Có thể khiến phản hồi trở thành sự thuận theo quyền lực |

Một câu hỏi đóng không tự là dẫn dắt. Nó phù hợp khi khái niệm, lựa chọn và mục đích đã rõ. Ngược lại, một câu mở vẫn có thể chứa giả định sai, như hỏi “vì sao giải pháp này làm việc của anh/chị nhanh hơn?”.

### 3.2. Viết lại theo hành vi và tình huống

Có thể thay bằng:

- “Với phiếu gần đây nhất, anh/chị đã thực hiện những bước nào từ lúc chuẩn bị đến lúc gửi?”
- “Khi nhận yêu cầu bổ sung, anh/chị có thông tin gì và làm gì tiếp?”
- “Có bước nào phải chờ hoặc hỏi thêm không? Xin mô tả một trường hợp.”
- “Với cách tương tác này, anh/chị sẽ tìm lý do trả lại ở đâu?”
- “Điểm nào giúp công việc, điểm nào gây khó hoặc chưa đủ rõ?”

Dùng mốc và ví dụ phù hợp giúp giảm hồi tưởng chung. Nếu cần phép đo thời gian toàn kỳ, vẫn phải kiểm tra dữ liệu hoặc thiết kế đo riêng; câu trả lời về một trường hợp không tự thành số trung bình vận hành.

### 3.3. Tránh gợi ý qua cách phản ứng

Người điều phối có thể dẫn dắt bằng việc khen một đáp án, ngắt lời khi có ý kiến trái hoặc liên tục hỏi lại chỉ với câu trả lời không mong muốn. Cần giữ phản ứng nhất quán và hỏi lý do theo cùng nguyên tắc.

Có thể hỏi cả bằng chứng hỗ trợ và trường hợp khác: “Có lúc nào cách này không phù hợp không?” hoặc “Điều gì sẽ khiến anh/chị chọn bước khác?”. Mục đích là hiểu điều kiện, không buộc người tham gia phải phê bình.

### 3.4. Thử câu hỏi trước khi dùng rộng

Nhờ một số người phù hợp diễn giải câu hỏi bằng lời của họ, cho biết đang nghĩ tới trường hợp nào và vì sao chọn câu trả lời. Nếu các cách hiểu khác nhau, sửa trước khi thu thập quy mô lớn.

Không chỉ kiểm tra lỗi chính tả hoặc xem người tham gia có bấm gửi được không. Câu hỏi phải tạo dữ liệu có ý nghĩa đối với quyết định.

## 4. Áp lực nhóm: ý kiến được nói ra có thể khác điều người tham gia biết

### 4.1. Những điều kiện gây áp lực

- Quản lý nêu kết luận trước khi người trực tiếp chia sẻ.
- Một người nói nhiều, trả lời thay hoặc phản bác mọi ví dụ khác.
- Người tham gia lo trải nghiệm được kể sẽ bị dùng để đánh giá cá nhân.
- Cuộc họp khen người đồng ý và khiến người nêu khó khăn phải tự bảo vệ.
- Nhóm muốn kết thúc nhanh nên gộp “không ai phản đối” thành đồng thuận.
- Người mới hoặc nhóm ít quyền quyết định không có kênh nói riêng.

Im lặng có nhiều nguyên nhân: không có ý kiến, chưa hiểu, chưa có thời gian nghĩ, không thuận điều kiện hoặc không muốn phát biểu trước nhóm. Không tự chọn một cách giải thích.

### 4.2. Điều phối để có nhiều góc nhìn hơn

Có thể:

1. Nêu mục đích tìm hiểu công việc và cách dùng thông tin.
2. Cho người tham gia ghi nhận riêng trước khi thảo luận chung.
3. Để người trực tiếp mô tả trường hợp trước phần giải thích hoặc kết luận.
4. Mời lần lượt các góc nhìn, cho phép chưa có ý kiến hoặc cần kiểm tra lại.
5. Tách buổi theo vai trò khi chênh lệch quyền lực làm khó việc chia sẻ.
6. Thu phản hồi không đồng thời qua kênh phù hợp, có cách hỏi tiếp nếu cần.
7. Tổng hợp cả điểm giống, khác và chưa rõ, không chỉ lời đồng ý.

Không hứa ẩn danh tuyệt đối nếu quy trình thực tế không bảo đảm được. Nếu dùng phản hồi không gắn tên trong phần tổng hợp, phải giải thích cách ghi nhận và giới hạn phù hợp trước khi thu thập.

### 4.3. Tách khám phá trải nghiệm khỏi quyết định quy tắc

Người có thẩm quyền cần tham gia quyết định, nhưng không phải mọi phần khảo sát đều cần họ hiện diện. Có thể thu thập trải nghiệm trước, đối chiếu nguồn, rồi đưa các lựa chọn hoặc bất đồng tới đúng người quyết định.

Ý kiến phổ biến không tự thay quy tắc. Quyền quyết định cũng không tự chứng minh rằng mọi người đều có cùng trải nghiệm. Hai loại thông tin phải được giữ riêng.

## 5. Kiểm soát thiên lệch trong ghi nhận và tổng hợp

Một cuộc trao đổi được tổ chức tốt vẫn có thể bị diễn giải lệch nếu chỉ giữ ý kiến phù hợp với phương án đã chọn.

Nên phân biệt:

| Nội dung | Ví dụ |
|---|---|
| Điều được nói hoặc quan sát | Một người mô tả đã phải hỏi lại danh mục chứng từ |
| Phạm vi | Một trường hợp của ca A, chưa kiểm tra ca B |
| Cách giải thích | Có thể hướng dẫn chưa đủ rõ |
| Bằng chứng cần kiểm tra | Hướng dẫn đã dùng, nội dung phản hồi và hồ sơ liên quan |
| Quyết định | Điều chỉnh hướng dẫn, khảo sát thêm hoặc chưa thay đổi |

Ghi cả trường hợp không phù hợp giả thuyết. Nếu một người làm được dễ dàng còn người khác gặp khó, hãy kiểm tra điều kiện và nguồn thông tin khác nhau. Không loại một phía chỉ vì số lượng ít hơn.

Khi có thể, để người khác rà soát cách phân loại ý kiến và kết luận quan trọng. Việc này kiểm tra lập luận; không biến sự đồng ý của người rà soát thành bằng chứng thay cho nguồn.

### Không sửa bằng số học một vấn đề thiết kế chưa rõ

Không tùy ý tăng trọng số lời nói của một người để bù nhóm thiếu rồi gọi kết quả là đại diện. Một cách điều chỉnh thống kê chỉ có ý nghĩa khi có thiết kế và thông tin phù hợp. Với khảo sát định tính, cần ghi góc nhìn còn thiếu và thu thập bổ sung theo câu hỏi.

## 6. Tình huống phiếu đề nghị chi: giữ đúng dữ kiện khi khảo sát

Bài dùng các quy tắc giả lập bắt buộc:

1. **Trước tiên kiểm tra số tiền là số nguyên dương.** Giá trị thiếu, 0, âm hoặc có phần thập phân không đủ điều kiện.
2. Nếu số tiền hợp lệ nhưng **thiếu chứng từ**, trả lại để bổ sung **trước khi chọn cấp duyệt**.
3. Phiếu hợp lệ và đủ chứng từ, **dưới 20.000.000 đồng**, do trưởng bộ phận duyệt.
4. Phiếu hợp lệ và đủ chứng từ, **từ 20.000.000 đồng**, do giám đốc duyệt.
5. Cần đo **thời gian chờ** và **tỷ lệ sai cấp**.

Không hỏi “anh/chị có đồng ý phiếu 25 triệu thiếu hồ sơ nên giao ngay giám đốc cho nhanh không?” để xác nhận quy tắc. Câu đó vừa gợi lợi ích chưa chứng minh vừa đề nghị hành vi trái dữ kiện.

Có thể hỏi trung tính: “Với phiếu 25 triệu đồng thiếu chứng từ, bước tiếp theo theo quy trình là gì? Trong thực tế anh/chị đã gặp trường hợp này ra sao?”. Kết quả đúng theo bài là trả lại bổ sung trước chọn cấp. Nếu lời kể khác, ghi nhận khác biệt giữa quy tắc và hiện trạng để kiểm tra, không tự tạo ngoại lệ.

### Định nghĩa phép đo để tránh diễn giải theo mong muốn

Dùng định nghĩa làm việc:

- **Thời gian chờ lượt giao đầu tiên:** thời điểm bắt đầu xử lý trừ thời điểm giao lượt đó, theo thời gian trôi qua. Lượt chưa bắt đầu phải báo riêng tuổi chờ tại thời điểm quan sát.
- **Tỷ lệ sai cấp khi giao lần đầu:** số phiếu hợp lệ, đủ chứng từ có cấp giao đầu tiên khác cấp chuẩn, chia tổng số phiếu hợp lệ, đủ chứng từ đã giao lần đầu trong cùng tập đo, nhân 100%.

Phiếu sai số tiền hoặc thiếu chứng từ chưa giao không thuộc mẫu số sai cấp. Mẫu số bằng 0 thì báo chưa có dữ liệu để tính. Mỗi phiếu tính một lần; không dùng số dòng giao lại hoặc gửi trùng như nhiều phiếu.

Chỉ khảo sát phiếu đã bắt đầu xử lý có thể bỏ nhóm chờ lâu còn mở. Chỉ hỏi người đã gửi thành công có thể bỏ khó khăn ở bước đầu. Khi báo cáo, cần nêu tập dữ liệu, nhóm người và hiện tượng được bao phủ; không dùng cùng từ “nhanh” để thay mọi loại thời gian.

## 7. Thực hành: kiểm tra một kết luận khảo sát

### Đề bài

Dùng quy tắc phiếu chi ở phần 6. Tổ chức giả lập có 30 người đề nghị: 18 người ca A và 12 người ca B. Đây là tập người đề nghị trong phạm vi bài, không bao gồm người duyệt hoặc nhóm báo cáo.

Nhóm BA mời sáu người gửi thường xuyên ở ca A do quản lý giới thiệu. Năm người tham gia, một người không phản hồi. Không có người ca B hoặc người ít gửi được mời.

Trong buổi chung có quản lý trực tiếp tham gia. Quản lý mở đầu: “Cách mới đã được lãnh đạo ủng hộ, chúng ta cần chốt hôm nay.” BA hỏi:

- **Q1:** “Tự động giao phiếu ngay sẽ nhanh và tiện hơn, đúng không?”
- **Q2:** “Vì sao anh/chị thường quên chứng từ?”
- **Q3:** “Nếu không phản đối thì coi như đồng ý bỏ bước kiểm tra hồ sơ trước khi giao nhé?”

Bốn người trả lời đồng ý Q1; một người nói “tôi cần xem thêm”. Không ai phát biểu phản đối Q3. Nhóm kết luận:

> “80% người dùng toàn tổ chức ủng hộ giao ngay; không ai gặp khó khăn; có thể bỏ kiểm tra chứng từ để giảm chờ.”

Chưa có dữ liệu vận hành, nguồn đo thời gian hoặc khảo sát bổ sung. Bài không cung cấp bằng chứng quản lý hay BA có quyền thay đổi quy tắc nghiệp vụ.

Hãy thực hiện:

1. Chỉ ra nguy cơ chọn mẫu, dẫn dắt và áp lực nhóm; nêu bằng chứng trong đề.
2. Tính tỷ lệ quan sát của Q1 và giải thích tỷ lệ đó mô tả chính xác phần nào.
3. Viết lại Q1–Q3 để tìm hiểu nhu cầu, trải nghiệm và bước xử lý mà không gợi đáp án.
4. Đề xuất một kế hoạch thu thập bổ sung: người/trường hợp, cách tổ chức và nguồn kiểm tra.
5. Xác định điều có thể kết luận và điều chưa đủ cơ sở; nêu quy tắc nào bị đề xuất vi phạm.
6. Viết một đoạn báo cáo sửa, giữ cả kết quả đã thu được và giới hạn.

### Tự đối chiếu: ba nguy cơ

| Loại | Bằng chứng | Hạn chế tạo ra |
|---|---|---|
| Chọn mẫu | Chỉ có người gửi thường xuyên ca A do quản lý chọn | Thiếu ca B, người ít gửi và tiêu chí chọn có thể thiên về một kiểu trải nghiệm |
| Không phản hồi | Một người được mời không trả lời | Chưa biết lý do và quan điểm; không được tính như đồng ý |
| Dẫn dắt | Q1 nêu sẵn “nhanh và tiện hơn”; gộp hai ý | Không biết người đồng ý đang nói về tốc độ, sự tiện lợi hay thuận theo cách hỏi |
| Giả định sai | Q2 mặc định người trả lời thường quên | Đã gán hành vi và nguyên nhân trước khi thu thập bằng chứng |
| Áp lực nhóm | Quản lý nêu sự ủng hộ của lãnh đạo và yêu cầu chốt | Có nguy cơ người tham gia khó nêu ý khác; chưa biết mức ảnh hưởng thực tế |
| Đồng thuận từ im lặng | Q3 lấy không phản đối làm chấp nhận | Không xác định được ý kiến từng người hoặc quyền quyết định |

Các điều kiện cho thấy kết luận chưa vững. Chúng không chứng minh cả bốn người đều không thực sự thích phương án. Cần cách hỏi và kiểm tra bổ sung để hiểu họ đánh giá gì và trong điều kiện nào.

### Tự đối chiếu: tỷ lệ và câu hỏi sửa

```text
Tỷ lệ trả lời đồng ý Q1 trong buổi = 4 / 5 × 100% = 80%
```

80% mô tả năm người đã tham gia đối với câu hỏi và điều kiện cụ thể. Nó chưa là tỷ lệ ủng hộ của 30 người đề nghị, càng không phải mọi người dùng trực tiếp/gián tiếp của tổ chức. Người cần xem thêm không tự là người phản đối; cần giữ đúng lựa chọn đó.

Có thể viết lại:

- **Q1:** “Với lần gửi phiếu gần đây, anh/chị chờ hoặc phải hỏi thêm ở bước nào? Nếu thay cách giao việc, kết quả nào sẽ hữu ích và điều gì cần giữ?” Nếu cần đánh giá riêng tốc độ và sự thuận tiện, tách thành các câu có định nghĩa rõ.
- **Q2:** “Khi chuẩn bị chứng từ cho một phiếu cụ thể, anh/chị dùng hướng dẫn nào? Có lúc nào phải bổ sung; lúc đó thông tin nào đã có và còn thiếu?”
- **Q3:** “Với phiếu có số tiền hợp lệ nhưng thiếu chứng từ, bước tiếp theo theo quy trình là gì? Anh/chị đã gặp tình huống nào khác trong thực tế, và có nguồn nào giải thích cách xử lý đó?”

Q3 sửa giúp tìm hiểu cách hiểu và hiện trạng. Nó không biến quy tắc đã cho thành lựa chọn tùy ý. Nếu có đề nghị thay đổi, cần ghi riêng nhu cầu, tác động và thẩm quyền quyết định.

### Tự đối chiếu: kế hoạch bổ sung

Một kế hoạch hợp lý có thể gồm:

1. Xem lại khung người đề nghị và chọn thêm góc nhìn ca B, người ít gửi, người từng bổ sung hoặc còn chờ theo câu hỏi định tính. Bố trí kênh/lịch phù hợp, không chỉ lấy người rảnh giờ dự án.
2. Trao đổi riêng hoặc cho phản hồi cá nhân trước phần thảo luận chung, giải thích mục đích và cách dùng thông tin. Dùng câu hỏi trung tính, trường hợp cụ thể và ghi cả điểm khác nhau.
3. Đi qua hồ sơ được phép sử dụng, đối chiếu hướng dẫn và quy tắc với đúng người có thẩm quyền. Phân biệt điều phải làm và cách làm hiện tại.
4. Kiểm tra dữ liệu số tiền, chứng từ, cấp giao đầu, dấu thời gian và nhóm còn chờ để đánh giá mức độ theo định nghĩa. Phỏng vấn chưa thay phép đo toàn kỳ.
5. Nếu thật sự cần ước lượng tỷ lệ ủng hộ, thiết kế câu hỏi, tập đích, cách chọn và xử lý không phản hồi phù hợp; không tái sử dụng 80% như một ước lượng đã có căn cứ.

Có thể cần nhóm tiếp nhận, người duyệt và người dùng báo cáo để hiểu tác động toàn quy trình. Họ không nằm trong tập 30 người đề nghị, nên phải ghi riêng thay vì trộn các nhóm rồi đổi mẫu số.

### Tự đối chiếu: kết luận và báo cáo

Có thể kết luận bốn trong năm người tham gia đã trả lời đồng ý câu Q1 như được đặt; một người cần thêm thông tin; không ghi nhận phản đối bằng lời ở Q3 trong buổi đó. Chưa thể kết luận không ai gặp khó khăn, mọi người đã đồng ý hoặc phương án làm giảm chờ.

Bỏ kiểm tra chứng từ trước giao vi phạm dữ kiện: phiếu có số tiền hợp lệ nhưng thiếu chứng từ phải được trả lại bổ sung trước chọn cấp. Ngoài ra vẫn phải kiểm tra số nguyên dương trước; giao “ngay mọi phiếu” có thể bỏ cả điều kiện đầu tiên.

Một đoạn báo cáo sửa có thể là:

> Buổi trao đổi có năm người gửi thường xuyên của ca A; bốn người trả lời đồng ý một câu hỏi gộp về tốc độ và sự thuận tiện, một người cần xem thêm. Mẫu chưa bao phủ ca B và người ít gửi, câu hỏi có gợi kết luận, buổi làm việc có điều kiện có thể tạo áp lực thuận theo. Kết quả chưa đủ để ước lượng tỷ lệ ủng hộ toàn tập hoặc kết luận giảm chờ. Đề nghị kiểm tra lại bằng câu hỏi trung tính, trường hợp và dữ liệu; quy tắc trả lại thiếu chứng từ trước chọn cấp vẫn là căn cứ áp dụng.

Báo cáo giữ thông tin đã có và giới hạn, không đổi kết quả thành câu chuyện ngược lại mà chưa có bằng chứng.

## 8. Đưa việc kiểm soát thiên lệch vào kế hoạch

Trước khi thu thập, ghi các nguy cơ có liên quan và cách kiểm tra. Sau mỗi vòng, so sánh mẫu thực tế với nhóm cần hiểu, xem lại câu hỏi gây hiểu khác và điều kiện khiến ý kiến khó xuất hiện.

Có thể dùng bảng ngắn:

| Nguy cơ | Biện pháp dự kiến | Dấu hiệu theo dõi | Cách xử lý nếu xảy ra |
|---|---|---|---|
| Thiếu ca làm việc | Tuyển theo các nhóm liên quan, dùng lịch phù hợp | Một nhóm chưa có cuộc hoàn thành | Đổi kênh, bổ sung nguồn hoặc nêu giới hạn |
| Câu hỏi gợi đáp án | Rà soát và thử câu hỏi trước | Người trả lời lặp từ của người hỏi nhưng khó nêu trường hợp | Viết lại, hỏi tình huống, xem lại khả năng dùng dữ liệu cũ |
| Một người lấn át | Ý kiến riêng trước, điều phối lượt | Người khác im lặng hoặc bị trả lời thay | Đổi hình thức, trao đổi riêng và xác nhận lại cách hiểu |
| Tổng hợp chỉ giữ ý thuận | Ghi phản ví dụ và rà soát lập luận | Kết luận không nhắc trường hợp khác hoặc phần chưa biết | Đối chiếu nguồn, sửa phạm vi và mức chắc chắn |

Không thể bảo đảm loại mọi ảnh hưởng khỏi khảo sát. Điều BA cần làm là thiết kế có chủ đích, giữ dấu vết và không dùng mức chắc chắn lớn hơn bằng chứng cho phép.

## 9. Tự kiểm tra trước khi sử dụng kết quả

- Ai chưa có cơ hội cung cấp thông tin, và điều đó ảnh hưởng kết luận nào?
- Mẫu đạt được có khác kế hoạch theo một cách quan trọng không?
- Câu hỏi có chứa giả định, đáp án mong muốn hoặc nhiều ý không?
- Người tham gia có điều kiện nêu trải nghiệm khác với người có quyền hoặc số đông không?
- Có đang coi im lặng, không phản hồi hoặc đã xem là đồng ý không?
- Điều được quan sát có bị biến thành nguyên nhân hoặc tỷ lệ rộng hơn không?
- Có nguồn, trường hợp hoặc cách hỏi khác để kiểm tra phần quyết định quan trọng không?
- Báo cáo có giữ đúng dữ kiện, quy tắc, giới hạn và việc tiếp theo không?

Nhận diện thiên lệch giúp BA chọn lại người, câu hỏi và cách tương tác khi cần. Giá trị cuối cùng là kết quả khảo sát phản ánh rõ điều đã biết, điều còn thiếu và căn cứ để đưa ra quyết định tiếp theo.