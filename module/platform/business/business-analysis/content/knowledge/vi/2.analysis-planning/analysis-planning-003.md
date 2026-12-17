# Lập kế hoạch công việc, nguồn lực và thời điểm khảo sát

Một kế hoạch khảo sát tốt không chỉ ghi “phỏng vấn vào thứ Ba”. Nó phải cho biết cần trả lời câu hỏi nào, ai cung cấp bằng chứng, ai phân tích, điều gì phải có trước, mất bao nhiêu công sức và khi nào kết quả đủ rõ để hỗ trợ quyết định.

Nếu chỉ xếp lịch họp, BA dễ rơi vào tình trạng đã gặp đủ người nhưng chưa đủ dữ kiện. Nếu chỉ liệt kê tài liệu cần viết, BA có thể bỏ qua thời gian chờ dữ liệu hoặc lịch xác nhận của chủ quy trình. Kế hoạch cần nối đầu ra phân tích với nguồn lực và thời điểm thực tế.

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Chia phạm vi phân tích thành các công việc có đầu ra và điều kiện hoàn thành.
- Phân biệt công sức, thời lượng, thời gian chờ và thời điểm lịch.
- Ước lượng theo công việc, năng lực thực có và mức bất định.
- Xếp lịch khảo sát theo phụ thuộc và khả năng tham gia của từng vai trò.
- Dự phòng, theo dõi và điều chỉnh kế hoạch khi dữ liệu hoặc chuyên gia đến muộn.

## 1. Bắt đầu từ quyết định cần hỗ trợ

Trước khi mở lịch, BA cần biết kế hoạch này phục vụ quyết định gì. Ví dụ:

> “Trong năm ngày làm việc giả lập, làm rõ quy trình duyệt phiếu, xác nhận quy tắc phân cấp và thống nhất bộ yêu cầu cùng cách đo ban đầu để nhóm tiếp tục thiết kế giải pháp.”

Mục tiêu này khác với “triển khai hệ thống trong năm ngày”. Nó xác định phần việc phân tích và điểm dừng có thể kiểm tra. Không hứa thời gian cho phát triển, tích hợp hoặc nghiệm thu toàn bộ hệ thống khi các công việc đó chưa được ước lượng.

Các câu hỏi đầu vào gồm:

- Phần quy trình, đơn vị hoặc nhóm người dùng nào nằm trong phạm vi?
- Quyết định cuối đợt cần dựa trên những bằng chứng nào?
- Điều gì đã được xác nhận, điều gì mới là giả định?
- Ai có quyền xác nhận quy tắc và ai có dữ liệu thực tế?
- Có mốc bắt buộc hoặc khoảng thời gian không thể khảo sát không?
- Nguồn lực thực có là bao nhiêu, sau khi trừ các công việc khác?

Nếu chưa biết quy mô dữ liệu hoặc số nhóm liên quan, có thể lập kế hoạch khảo sát sơ bộ trước rồi cập nhật ước lượng. Cần ghi điều kiện của ước lượng, thay vì trình bày một con số quá chính xác khi đầu vào còn mơ hồ.

## 2. Chia công việc theo kết quả cần đạt

“Phỏng vấn”, “phân tích” hoặc “viết tài liệu” quá rộng để theo dõi. Mỗi công việc nên có đầu vào, người thực hiện, đầu ra, điều kiện hoàn thành và phụ thuộc.

Một mẫu công việc:

```text
Mã công việc:
Câu hỏi hoặc quyết định cần hỗ trợ:
Đầu vào cần có:
Người thực hiện và người tham gia:
Đầu ra:
Điều kiện hoàn thành:
Công sức ước lượng:
Phụ thuộc và khoảng lịch phù hợp:
Giả định, rủi ro:
```

Ví dụ:

```text
Mã: KS-02
Mục đích: Hiểu cách người tiếp nhận kiểm tra phiếu và chuyển trả.
Đầu vào: Câu hỏi khảo sát, quy tắc đang áp dụng, một số phiếu mẫu.
Người thực hiện: BA; người tham gia: người tiếp nhận.
Đầu ra: Ghi chú có ví dụ, điểm khác giữa hướng dẫn và cách làm thật,
        danh sách nội dung cần kiểm chứng.
Hoàn thành khi: Đã đối chiếu lại các điểm chính với người tham gia;
                câu hỏi chưa rõ được ghi người xử lý và bước tiếp theo.
Công sức buổi trao đổi: 1 giờ của BA và 1 giờ của người tiếp nhận.
```

Một giờ trao đổi không mặc nhiên bao gồm thời gian chuẩn bị, phân tích và sửa kết quả sau đó. Những phần này cần được tính riêng hoặc nêu rõ đã nằm trong ước lượng nào để tránh bỏ sót và tính trùng.

Không cần chia đến mức mỗi câu hỏi phỏng vấn thành một công việc. Mức chi tiết phù hợp là đủ để thấy phụ thuộc, giao người và phát hiện chậm sớm.

## 3. Phân biệt bốn loại thời gian

| Khái niệm | Ý nghĩa | Ví dụ |
|---|---|---|
| Công sức | Tổng thời gian nguồn lực thực sự làm việc. | BA cần 3 giờ để tổng hợp quy trình và bảng quy tắc. |
| Thời lượng thực hiện trên lịch | Khoảng lịch từ bắt đầu đến hoàn thành, theo lịch làm việc và cách bố trí. | 3 giờ công của BA có thể được chia thành hai ngày vì các lịch họp khác. |
| Thời gian chờ | Khoảng chưa thể tiếp tục do chờ dữ liệu, phản hồi hoặc điều kiện khác. | Chủ dữ liệu cần một ngày mới cấp được bản trích xuất. |
| Thời điểm hoặc khung lịch | Mốc thực tế có thể đặt công việc. | Chủ quy trình chỉ có mặt D3 từ 11:00 đến 12:00. |

Không cộng công sức rồi đổi thẳng thành số ngày nếu chưa kiểm tra năng lực và lịch. Hai BA cũng không nhất thiết giảm một cuộc phỏng vấn một giờ thành nửa giờ. Một số công việc có thể chia song song; một số phụ thuộc vào cùng chuyên gia hoặc quyết định nên không thể rút ngắn bằng cách thêm người.

Với một cuộc họp một giờ có BA và ba người nghiệp vụ, thời gian lịch là một giờ nhưng tổng công sức tham gia là bốn giờ-người. Khi lập kế hoạch nguồn lực, cần thấy cả hai góc nhìn.

### Năng lực phải tính theo thời gian thực có

Nếu một BA có tám giờ làm việc danh nghĩa nhưng chỉ dành bốn giờ mỗi ngày cho đợt khảo sát, kế hoạch phải dùng bốn giờ. Cần trừ thời gian công việc khác theo phân bổ thực tế, tránh xếp kín lịch rồi xem mọi việc phát sinh là lỗi cá nhân.

Cũng cần xem năng lực phù hợp: người hiểu ý nghĩa quy tắc không nhất thiết có quyền xác nhận chính sách; người quản lý dữ liệu không nhất thiết biết cách vận hành hàng ngày. Chọn đúng vai trò quan trọng hơn chỉ tìm người còn trống lịch.

## 4. Xác định phụ thuộc trước khi đặt cuộc họp

Một cuộc họp có đủ người nhưng thiếu đầu vào có thể tạo rất ít giá trị. BA nên xác định công việc nào thực sự cần kết quả của công việc khác.

Ví dụ:

```mermaid
flowchart LR
    A[Chuẩn bị mục tiêu và câu hỏi] --> B[Khảo sát người tiếp nhận]
    A --> C[Khảo sát người duyệt]
    A --> X[Chuẩn bị dữ liệu nguồn]
    X --> D[Phân tích phiếu mẫu]
    B --> E[Tổng hợp hiện trạng và quy tắc]
    C --> E
    D --> E
    E --> F[Workshop xác nhận]
    F --> G[Cập nhật bộ yêu cầu]
    F --> I[Hoàn thiện kế hoạch đo]
    D --> I
    G --> H[Rà soát với chủ quy trình]
    I --> H
```

Có thể chuẩn bị bảng câu hỏi và yêu cầu dữ liệu cùng một đợt. Có thể phỏng vấn các nhóm độc lập khi đủ điều kiện. Nhưng workshop xác nhận cần có bản tổng hợp đủ dùng; không nên gọi kết quả sơ bộ thiếu một nguồn bắt buộc là kết quả đã hoàn tất.

Các phụ thuộc nên có người chịu trách nhiệm và thời điểm cần có. “Chờ dữ liệu” là mô tả tình trạng; “chủ dữ liệu bàn giao trước D2 09:00, BA kiểm tra đủ các trường trong buổi sáng D2” là một thỏa thuận có thể theo dõi.

Thời điểm khảo sát cũng cần xét tính đại diện. Quan sát hoạt động lúc quá ít việc có thể không cho thấy khó khăn lúc cao điểm. Ngược lại, yêu cầu chuyên gia tham gia một buổi dài đúng giờ xử lý cao điểm có thể gây gián đoạn. Có thể chọn trao đổi ngắn, quan sát có mục tiêu hoặc kết hợp dữ liệu của nhiều thời điểm.

## 5. Ví dụ kế hoạch năm ngày cho quy trình duyệt phiếu

### 5.1. Phạm vi và quy tắc giả lập

Đợt phân tích làm rõ kiểm tra đầu vào, phân cấp duyệt và cách đo kết quả. Số tiền tính bằng đồng Việt Nam. Áp dụng nguyên vẹn:

1. Kiểm tra trước tiên số tiền là **số nguyên dương**.
2. Nếu hợp lệ nhưng thiếu chứng từ, trả lại bổ sung **trước khi chọn cấp duyệt**.
3. Hợp lệ, đủ chứng từ, dưới **20.000.000 đồng**: trưởng bộ phận duyệt.
4. Hợp lệ, đủ chứng từ, từ **20.000.000 đồng**: giám đốc duyệt.
5. Đo thời gian chờ và tỷ lệ sai cấp.

Phạm vi không bao gồm tự động chấp thuận khoản chi, giải ngân hoặc xây xong hệ thống. Đợt này cần một bộ kết quả phân tích được chủ quy trình rà soát, không chỉ biên bản đã gặp đủ người.

Các ví dụ phải được chuẩn bị trong khảo sát và rà soát: số tiền 0, số âm, số có phần lẻ, phiếu thiếu chứng từ, 19.999.999 đồng và đúng 20.000.000 đồng đủ chứng từ. Không tự làm tròn số có phần lẻ để coi là hợp lệ.

### 5.2. Nguồn lực và lịch khả dụng

D1–D5 là năm ngày làm việc giả lập liên tiếp, không gắn với ngày lễ thực tế. Mọi khung giờ dùng cùng múi giờ.

- **BA:** dành tối đa bốn giờ/ngày, trong các khung 09:00–12:00 và 14:00–15:00.
- **Người tiếp nhận:** phỏng vấn D1 11:00–12:00; tham gia workshop D3 11:00–12:00.
- **Đại diện cấp duyệt:** phỏng vấn D2 10:00–11:00; tham gia workshop D3 11:00–12:00.
- **Chủ quy trình:** workshop D3 11:00–12:00; rà soát cuối D4 14:00–15:00.
- **Chủ dữ liệu:** dành hai giờ D1 14:00–16:00 để chuẩn bị bản trích xuất, bàn giao sẵn dùng trước D2 09:00.

Trong ví dụ, các khung này đã được thống nhất. Khi làm thật, BA cần xác nhận người tham gia và mục đích buổi làm việc; việc có một ô trống trên lịch không tự chứng minh người đó đã nhận trách nhiệm.

### 5.3. Danh mục công việc và công sức

| Mã | Công việc và đầu ra | Công sức BA | Phụ thuộc chính |
|---|---|---:|---|
| A | Chuẩn bị phạm vi, câu hỏi, mẫu ghi nhận và yêu cầu dữ liệu. | 1,5 giờ | Mục tiêu đợt phân tích đã rõ. |
| B | Khảo sát người tiếp nhận; ghi nhận cách kiểm tra và chuyển trả. | 1 giờ | A. |
| C | Khảo sát đại diện cấp duyệt; ghi nhận cách phân công, xem xét và điểm vướng. | 1 giờ | A. |
| D | Kiểm tra, phân tích phiếu mẫu; lập danh sách sai lệch và câu hỏi. | 2 giờ | A và bản trích xuất đủ dùng. |
| E | Tổng hợp hiện trạng, bảng quy tắc và các vấn đề cần xác nhận. | 3 giờ | B, C, D. |
| F | Workshop xác nhận; ghi quyết định, điểm mở và người xử lý. | 1 giờ | E. |
| G | Cập nhật bộ yêu cầu và ví dụ chấp nhận theo quyết định. | 2 giờ | F. |
| I | Hoàn thiện định nghĩa chỉ số, nguồn dữ liệu và kế hoạch đo. | 1,5 giờ | D, F. |
| H | Rà soát cuối với chủ quy trình; ghi xác nhận và vấn đề còn lại. | 1 giờ | G, I. |
| DP | Dự phòng xử lý điều chỉnh phát sinh sau rà soát. | 2 giờ dự phòng | Sau H, khi có phát sinh. |

Công sức BA cho các công việc A–I, không tính DP, là **14 giờ**. Dự phòng là **2 giờ**, tổng thời gian BA được bố trí hoặc giữ chỗ là **16 giờ**. Năng lực danh nghĩa trong năm ngày là **20 giờ**; phần còn lại không tự biến thành thời gian thay thế cho mọi buổi họp vì còn phụ thuộc lịch của người khác.

Ngoài BA, người tiếp nhận cần hai giờ, đại diện cấp duyệt hai giờ, chủ quy trình hai giờ và chủ dữ liệu hai giờ. Tổng công sức của các nguồn lực cho phần công việc cơ sở là **22 giờ-người**, đã gồm 14 giờ của BA, chưa gồm hai giờ dự phòng của BA. Thời gian chuẩn bị dữ liệu của chủ dữ liệu không được cộng nhầm vào công sức BA.

Các ước lượng này chỉ đúng với phạm vi nhỏ và giả định đã nêu. Nếu có thêm nhiều đơn vị, cần lấy dữ liệu từ nhiều hệ thống hoặc phải khảo sát nhiều loại chứng từ, phải ước lượng lại.

### 5.4. Lịch thực hiện khả thi

| Ngày | Khung giờ | Công việc của BA | Người khác hoặc điều kiện liên quan |
|---|---|---|---|
| D1 | 09:00–10:30 | A — chuẩn bị. | Gửi đủ mục tiêu và yêu cầu dữ liệu trong đầu ra A. |
| D1 | 11:00–12:00 | B — khảo sát tiếp nhận. | Người tiếp nhận tham gia. |
| D2 | 09:00–10:00 | D — phân tích dữ liệu, phần 1. | Bản trích xuất đã sẵn dùng. |
| D2 | 10:00–11:00 | C — khảo sát cấp duyệt. | Đại diện cấp duyệt tham gia. |
| D2 | 11:00–12:00 | D — phân tích dữ liệu, phần 2. | Hoàn thành hai giờ của D. |
| D2 | 14:00–15:00 | E — tổng hợp, phần 1. | B, C, D đều hoàn thành. |
| D3 | 09:00–11:00 | E — tổng hợp, phần 2. | Hoàn thành ba giờ của E. |
| D3 | 11:00–12:00 | F — workshop xác nhận. | Người tiếp nhận, đại diện cấp duyệt, chủ quy trình. |
| D3 | 14:00–15:00 | G — cập nhật yêu cầu, phần 1. | Dùng quyết định từ F. |
| D4 | 09:00–10:00 | G — cập nhật yêu cầu, phần 2. | Hoàn thành hai giờ của G. |
| D4 | 10:00–11:30 | I — kế hoạch đo. | Có kết quả D và F. |
| D4 | 14:00–15:00 | H — rà soát cuối. | Chủ quy trình tham gia; G và I đã sẵn sàng. |
| D5 | 09:00–11:00 | DP — giữ chỗ xử lý phát sinh. | Dùng khi có điều chỉnh sau H. |

Lịch không xếp BA quá bốn giờ/ngày. Dự phòng D5 không được trình bày là hai giờ công việc chắc chắn sẽ xảy ra; nếu không phát sinh, BA không cần tạo thêm việc cho đầy lịch.

Trong ví dụ, mốc cuối được đặt là **D5 15:00**, gồm xử lý điều chỉnh trong dự phòng nếu có. Nếu sau H phát sinh việc vượt hai giờ hoặc cần một vòng xác nhận khác, phải phân tích lại khả năng đạt mốc; không mặc định dự phòng đủ cho mọi thay đổi.

## 6. Đưa dữ liệu đo lường vào kế hoạch khảo sát

Vì đợt phân tích phải chuẩn bị đánh giá sau thay đổi, yêu cầu dữ liệu không chỉ lấy số tiền. Cần biết trường nào phục vụ phép đo nào.

| Câu hỏi | Dữ liệu cần khảo sát | Điểm phải làm rõ |
|---|---|---|
| Phiếu có đủ điều kiện để phân cấp không? | Số tiền, trạng thái chứng từ tại thời điểm phân. | Không dùng trạng thái đã bổ sung sau đó để che lỗi ban đầu. |
| Phân lần đầu có đúng cấp không? | Mã phiếu, cấp phân lần đầu, số tiền và chứng từ tương ứng. | Mỗi phiếu tính một lần theo quy ước; sửa lại không xóa lỗi ban đầu. |
| Chờ ở cấp duyệt bao lâu? | Thời điểm giao vào hàng đợi và bắt đầu xem xét. | Cùng múi giờ, đúng ý nghĩa sự kiện, phát hiện mốc thiếu. |
| Có phiếu bị bỏ quên không? | Phiếu đã giao nhưng chưa bắt đầu xem xét, thời điểm chốt. | Báo số lượng và tuổi hàng chờ, không gán thời gian chờ bằng 0. |

Trong tình huống này:

```text
Thời gian chờ = Bắt đầu xem xét − Được giao vào hàng đợi duyệt

Tỷ lệ sai cấp =
    Số phiếu đủ điều kiện được phân lần đầu sai cấp
    / Tổng số phiếu đủ điều kiện đã được phân cấp lần đầu
    × 100%
```

Phiếu đủ điều kiện có số tiền nguyên dương và đủ chứng từ. Nếu mẫu số bằng 0 thì tỷ lệ chưa xác định. Phiếu chưa đủ điều kiện lọt vào hàng duyệt là lỗi kiểm soát đầu vào cần ghi riêng. BA cần thống nhất phạm vi và kỳ đo, không chỉ ghi hai công thức.

Kế hoạch nên chỉ rõ ai cấp dữ liệu, BA kiểm tra lúc nào và ai tiếp tục đo sau triển khai. Nếu dữ liệu chưa có trường bắt đầu xem xét, cần ghi khoảng trống và yêu cầu bổ sung, thay vì dùng thời điểm có quyết định rồi đổi tên thành thời gian chờ.

Dùng dữ liệu giả lập cho trao đổi quy tắc khi chưa có dữ liệu thật có thể giúp tiếp tục công việc, nhưng phải đánh dấu rõ. Nó không thay thế mức nền vận hành thực tế.

## 7. Dự phòng và theo dõi kế hoạch

### Dự phòng cần gắn với rủi ro

Một khoảng dự phòng có lý do dễ quản lý hơn việc cộng một tỷ lệ tùy ý vào mọi công việc. Với ví dụ trên, hai giờ cuối để xử lý điều chỉnh nhỏ sau rà soát. Nó không phải thời gian dành sẵn cho một lần khảo sát lại toàn bộ hoặc thay đổi phạm vi lớn.

Những rủi ro cần theo dõi có thể gồm:

| Rủi ro | Tín hiệu sớm | Cách chuẩn bị |
|---|---|---|
| Dữ liệu không kịp trước D2 09:00. | Chưa xác nhận nguồn hoặc cấu trúc trước cuối D1. | Chốt trường bắt buộc, kiểm tra một mẫu sớm, xác định người xử lý. |
| Đại diện cấp duyệt đổi lịch. | Chưa xác nhận tham gia hoặc có lịch nghiệp vụ trùng. | Tìm người thay thế đủ hiểu biết, kiểm tra quyền xác nhận; xác định khung bù. |
| Workshop không đủ căn cứ. | E còn giả định quan trọng chưa được kiểm chứng. | Gửi câu hỏi mở trước, phân biệt quyết định có thể chốt và phần phải để lại. |
| Phạm vi mở rộng. | Thêm đơn vị, thêm loại chi hoặc tích hợp. | Phân tích tác động và xin quyết định trong cơ chế quản trị đã thống nhất. |

Người thay thế có mặt không đồng nghĩa có đủ thẩm quyền. Có thể dùng họ để thu thập cách làm, nhưng vẫn cần người đúng quyền xác nhận chính sách.

### Theo dõi theo đầu ra và phụ thuộc

Mỗi lần cập nhật ngắn, BA nên nêu: công việc nào đã đạt điều kiện hoàn thành, việc nào bị chặn, điều gì sắp cần từ người khác, dự kiến mốc nào thay đổi và lựa chọn xử lý là gì.

“Đã làm 80% tài liệu” thường khó dùng để quyết định nếu phần còn lại là một quy tắc quan trọng. Cách báo rõ hơn là: “Đã mô tả luồng chính và điều kiện tiền; chưa xác nhận danh mục chứng từ nên chưa hoàn thành bảng quy tắc đầu vào”.

Khi kế hoạch thay đổi, cập nhật công việc, công sức còn lại, lịch và phụ thuộc. Giữ lý do thay đổi đủ để người liên quan hiểu; không chỉ kéo ngày trên lịch rồi giữ nguyên mọi cam kết khác.

## 8. Bài thực hành: chuyên gia đổi lịch

### Đề bài

Dùng nguyên kế hoạch, phạm vi, công sức và lịch BA ở mục 5. Mốc cuối là D5 15:00. Dữ liệu vẫn sẵn trước D2 09:00.

Có thay đổi:

- Đại diện cấp duyệt không thể tham gia C vào D2 10:00–11:00; khung thay thế duy nhất là **D3 09:00–10:00**.
- Công việc E chỉ được coi là bắt đầu sau khi B, C và D hoàn thành; vẫn cần đủ **ba giờ BA**.
- Workshop F cần đủ E và các thành phần đã nêu. Nếu lỡ D3 11:00–12:00, khung chung tiếp theo là **D4 11:00–12:00**.
- Nếu lỡ rà soát H vào D4 14:00–15:00, chủ quy trình chỉ còn khung **D5 14:00–15:00**.
- G vẫn cần hai giờ BA sau F; I vẫn cần 1,5 giờ sau D và F; H phải sau cả G và I.
- Nhóm muốn giữ **hai giờ BA dự phòng sau H** để xử lý điều chỉnh, trong lịch khả dụng đã nêu. Không có làm thêm giờ hoặc người BA thứ hai.

Trả lời:

1. Vì sao tổng công sức không đổi nhưng lịch ban đầu không còn khả thi?
2. E có thể hoàn thành sớm nhất khi nào? Có giữ được F ở D3 11:00 không?
3. Lập một lịch khả thi cho F, G, I và H sau thay đổi, chưa tính hai giờ dự phòng sau H.
4. Có vừa giữ mốc D5 15:00 vừa giữ đủ hai giờ dự phòng sau H không?
5. Đề xuất ít nhất hai lựa chọn cần trao đổi với người liên quan; nêu tác động thay vì chỉ nói “cần thêm người”.

Hãy tự lập lịch trước khi đọc phần đối chiếu.

### Tự đối chiếu

**1. Công sức không đồng nghĩa thời gian lịch**

C chuyển sang D3 nên E chưa được bắt đầu ở D2 như kế hoạch cũ. E cần đủ đầu vào và ba giờ làm việc. Khung workshop có nhiều người cố định làm phát sinh thời gian chờ, dù số giờ BA cho công việc vẫn giữ nguyên.

**2. Thời điểm sớm nhất của E**

Sau C kết thúc D3 10:00, BA làm E từ 10:00–12:00 được hai giờ, tiếp tục 14:00–15:00 thêm một giờ. E hoàn thành sớm nhất D3 15:00 trong lịch đã cho. Do đó không đủ điều kiện giữ F tại D3 11:00.

D2 10:00–11:00 vừa được giải phóng có thể dùng cho việc độc lập phù hợp, nhưng không biến E thành hoàn thành sớm hơn khi một đầu vào bắt buộc vẫn chưa có. Nếu muốn cho phép tổng hợp sơ bộ trước C, phải thay cách tổ chức công việc một cách có lý do và ước lượng phần làm lại; đề bài hiện không cho giả định đó.

**3. Một lịch sau thay đổi**

| Công việc | Khung thực hiện |
|---|---|
| F | D4 11:00–12:00. |
| G, phần 1 | D4 14:00–15:00. |
| G, phần 2 | D5 09:00–10:00. |
| I | D5 10:00–11:30. |
| H | D5 14:00–15:00. |

Lịch đáp ứng phụ thuộc và không vượt năng lực BA. G có thể đổi thứ tự với I nếu vẫn giữ điều kiện và đủ trước H; không có yêu cầu bắt buộc G phải trước I.

**4. Dự phòng không còn nằm trong mốc**

H kết thúc đúng D5 15:00, cũng là cuối lịch khả dụng D5. Không còn hai giờ BA sau H trong mốc đó. Vì vậy, có thể bố trí rà soát cuối vào hạn nhưng **không thể đồng thời giữ nguyên hai giờ dự phòng sau rà soát** theo các ràng buộc đề bài.

Không lấy khoảng trống trước H rồi gọi là dự phòng sau H. Cũng không tự đổi lịch BA sang buổi tối khi đề bài không có năng lực đó.

**5. Các lựa chọn có thể trao đổi**

- Tìm đại diện khác đủ hiểu biết cho C ở khung sớm hơn, làm rõ nội dung nào họ có thể cung cấp và nội dung nào vẫn cần đúng người xác nhận. Chỉ hữu ích nếu chất lượng đầu vào và thẩm quyền cần thiết được bảo đảm.
- Thương lượng khung chung hoặc rà soát sớm hơn với chủ quy trình, nhưng phải bảo đảm E, G và I đủ sẵn sàng; không chỉ đổi ngày họp trên giấy.
- Chuyển mốc cuối sang sau D5 để giữ thời gian xử lý điều chỉnh; xác định cụ thể lịch BA và người cần xác nhận tiếp theo thay vì mặc định ngày sau ai cũng trống.
- Nếu người có thẩm quyền chấp nhận giảm dự phòng trong bối cảnh phù hợp, ghi rõ rủi ro còn lại và cách xử lý khi có điều chỉnh. Đây là một quyết định về mức bảo đảm, không phải chứng minh kế hoạch cũ vẫn nguyên vẹn.

Việc thêm người chỉ có ích khi công việc có thể chia và người mới có đủ bối cảnh. Nó không tự tạo thêm khung tham gia cho chuyên gia hoặc bỏ phụ thuộc E trước F. Kế hoạch tốt giúp các bên thấy chính xác điều kiện nào cần thay đổi để đạt một cam kết có thể thực hiện.