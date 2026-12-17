# Phân biệt đầu vào, hoạt động, đầu ra, kết quả và tác động

> **Trọng tâm bài học:** Phân biệt nguồn lực, công việc, sản phẩm bàn giao, thay đổi quan sát được và lợi ích rộng hơn trong cùng một sáng kiến sản phẩm. **Nguyên tắc cốt lõi:** Mỗi mũi tên giữa các tầng là một giả thuyết cần kiểm chứng; hoàn thành đầu ra không tự chứng minh kết quả hay tác động.

## Mục tiêu học tập

- Phân loại một mục tiêu hoặc chỉ số theo năm tầng của chuỗi giá trị, có nêu phạm vi phân tích.
- Xây dựng một chuỗi có quan hệ hợp lý từ nguồn lực đến lợi ích mong muốn và chỉ ra giả định tại mỗi mũi tên.
- Chuyển mục tiêu giao tính năng thành mục tiêu thay đổi có đối tượng, mức nền, thời hạn và chỉ số bảo vệ.
- Tính đúng tỷ lệ, chênh lệch điểm phần trăm và mức giảm tương đối từ dữ liệu hồ sơ.
- Kiểm tra giới hạn quy kết nhân quả và lựa chọn tiếp tục, điều chỉnh hoặc dừng từ bằng chứng hiện có.

Một nhóm sản phẩm có thể hoàn thành mọi hạng mục trong kế hoạch nhưng người dùng vẫn gặp nguyên vấn đề cũ. Ngược lại, nhóm có thể bỏ một tính năng đã dự kiến, sửa một bước nhỏ trong quy trình và tạo ra cải thiện đáng kể. Để đánh giá đúng hai tình huống này, người làm sản phẩm cần phân biệt **đã dùng gì, đã làm gì, đã tạo ra gì, điều gì thay đổi và thay đổi đó có giá trị gì**.

Trong quản lý sản phẩm, chuỗi này giúp nối việc xác định vấn đề, kiểm chứng giả thuyết và định vị sản phẩm với ưu tiên tính năng, lộ trình, ra mắt và điều chỉnh bằng số liệu. Nó là cách diễn đạt một lập luận về giá trị, không phải bằng chứng tự động rằng sản phẩm đã tạo ra giá trị.

## 1. Năm câu hỏi cần trả lời

| Tầng | Thuật ngữ thường gặp | Câu hỏi chính | Ví dụ trong phát triển sản phẩm |
|---|---|---|---|
| Đầu vào | Input | Có những nguồn lực và điều kiện nào? | Thời gian của kỹ sư, ngân sách, dữ liệu nền, quyền truy cập hệ thống |
| Hoạt động | Activity | Nhóm thực hiện những công việc gì? | Quan sát người dùng, thiết kế, lập trình, chạy thử nghiệm |
| Đầu ra | Output | Công việc tạo ra sản phẩm bàn giao nào? | Luồng gửi hồ sơ mới, báo cáo nghiên cứu, bộ hướng dẫn đã phát hành |
| Kết quả | Outcome | Người dùng hoặc hệ thống thay đổi như thế nào? | Ít hồ sơ phải sửa hơn, người dùng hoàn thành việc nhanh hơn |
| Tác động | Impact | Những thay đổi đó đóng góp vào lợi ích hoặc hệ quả rộng hơn nào? | Giảm gánh nặng vận hành, cải thiện khả năng tiếp cận dịch vụ, phát triển kinh doanh bền vững |

Một cách nhớ ngắn:

```mermaid
flowchart LR
    I["Đầu vào: dùng gì?"] -->|Huy động được| A["Hoạt động: làm gì?"]
    A -->|Đạt tiêu chí nghiệm thu| O["Đầu ra: tạo ra gì?"]
    O -->|Tiếp cận và sử dụng đúng| R["Kết quả: đổi điều gì?"]
    R -->|Duy trì lợi ích ròng| P["Tác động: có ích hoặc hại gì?"]
    O --> G["Theo dõi người bỏ dở và bị chặn"]
    G --> D["Đối chiếu chỉ số bảo vệ"]
    R --> D
    D -->|Có hệ quả xấu| H["Điều chỉnh giả thuyết hoặc phạm vi"]
    H --> A
```

Mỗi mũi tên là một giả thuyết cần được xem xét. Có thêm ngân sách không bảo đảm hoạt động hiệu quả; phát hành thêm tính năng không bảo đảm người dùng thay đổi hành vi; thay đổi hành vi cũng chưa chắc mang lại lợi ích ròng.

Nhánh kiểm tra chỉ số bảo vệ là vòng phản hồi, không phải tầng thứ sáu của chuỗi giá trị. Nó buộc nhóm quay lại điều chỉnh khi một đầu ra làm người dùng khó hoàn thành việc, dù chỉ số kết quả chính có vẻ tốt lên.

### 1.1. Phải xác định ranh giới trước khi phân loại

Các nhãn phụ thuộc vào **đơn vị phân tích và phạm vi can thiệp**, không chỉ phụ thuộc vào tên chỉ số.

- Với nhóm nghiên cứu, bộ dữ liệu đã làm sạch có thể là đầu ra. Với nhóm xây tính năng sử dụng bộ dữ liệu đó, nó lại là đầu vào.
- Với nhóm phát triển một khóa học, khóa học được phát hành là đầu ra; người học áp dụng được kỹ năng vào công việc là kết quả.
- Với một sáng kiến cải thiện quy trình thanh toán, giảm giao dịch thất bại có thể là kết quả trực tiếp. Lợi ích duy trì niềm tin và giữ khách hàng cần được kiểm chứng ở tầng xa hơn.

Trước khi tranh luận một chỉ số thuộc tầng nào, hãy thống nhất: **đang xét nhóm nào, can thiệp nào, người hưởng lợi nào và thay đổi nào**. Tính nhất quán của lập luận quan trọng hơn việc ép mọi chỉ số vào một nhãn dùng chung cho mọi tổ chức.

## 2. Hiểu đúng từng tầng

### 2.1. Đầu vào: nguồn lực để có thể hành động

Đầu vào gồm những gì sáng kiến cần sử dụng hoặc huy động:

- Con người và năng lực: kỹ thuật, thiết kế, nghiên cứu, vận hành, bán hàng.
- Thời gian và ngân sách.
- Dữ liệu, công nghệ, hạ tầng và công cụ sẵn có.
- Quyền truy cập, sự phối hợp và điều kiện tổ chức cần thiết.

Ví dụ: “Hai kỹ sư làm trong bốn tuần” mô tả nguồn lực được phân bổ, không mô tả số tính năng hoàn thành hoặc giá trị đã tạo ra.

Đầu vào giúp kiểm tra tính khả thi và chi phí cơ hội. Khi chọn một sáng kiến, nhóm đồng thời không dùng nguồn lực đó cho việc khác. Vì vậy, “chúng ta còn đủ ngân sách” chưa phải lý do để làm một tính năng.

Cần phân biệt nguồn lực thực có với giả định. “Có dữ liệu lịch sử đầy đủ” chỉ được ghi là đầu vào sẵn sàng sau khi đã xác nhận quyền truy cập, chất lượng và độ phủ phù hợp.

### 2.2. Hoạt động: những việc nhóm thực hiện

Hoạt động là hành động biến nguồn lực thành thứ có thể bàn giao hoặc học được:

- Phỏng vấn, quan sát và phân tích yêu cầu hỗ trợ.
- Lập bản đồ quy trình và xác định điểm vướng.
- Thiết kế, lập trình, kiểm thử và phát hành.
- Tổ chức thử nghiệm, hướng dẫn sử dụng và đo lường.

“Phỏng vấn 12 người dùng” là hoạt động. Nó có thể cần thiết, nhưng số cuộc phỏng vấn không chứng minh nhóm đã hiểu đúng vấn đề. Chất lượng mẫu, cách đặt câu hỏi và việc kiểm tra bằng chứng trái chiều mới quyết định hoạt động đó có ích đến đâu.

Chỉ số hoạt động hữu ích để theo dõi tiến độ và tìm nút thắt. Nếu nhóm dành phần lớn thời gian xử lý lỗi phát hành, đó là tín hiệu vận hành quan trọng. Tuy nhiên, không nên dùng số giờ họp hoặc số tác vụ đã đóng làm thước đo thay thế cho thành công của sản phẩm.

### 2.3. Đầu ra: thứ được tạo ra và bàn giao

Đầu ra là sản phẩm trực tiếp của hoạt động. Nó có thể hữu hình hoặc vô hình:

- Một luồng giao diện, API, báo cáo hoặc chức năng đã phát hành.
- Một bản tổng hợp nghiên cứu có bằng chứng và khuyến nghị.
- Một quy trình hỗ trợ mới, bộ tài liệu hoặc cơ chế cảnh báo đã triển khai.

Phân biệt hoạt động và đầu ra bằng động từ và vật được tạo ra:

| Hoạt động | Đầu ra tương ứng |
|---|---|
| Phân tích các hồ sơ thường bị trả lại | Danh sách nguyên nhân có bằng chứng và mức độ phổ biến |
| Thiết kế luồng gửi yêu cầu | Nguyên mẫu đáp ứng các tình huống đã thống nhất |
| Lập trình và kiểm thử | Phiên bản có kiểm tra dữ liệu trước khi gửi |
| Hướng dẫn nhân viên sử dụng | Tài liệu và buổi hướng dẫn đã được cung cấp |

Đầu ra cần tiêu chí nghiệm thu: ai có thể sử dụng, chức năng nào hoạt động, yêu cầu chất lượng nào được đáp ứng. “Có màn hình mới” chưa đủ nếu người dùng không truy cập được hoặc thao tác chính bị lỗi.

Nhóm thường kiểm soát đầu ra trực tiếp hơn kết quả, nhưng vẫn có thể phụ thuộc vào nhà cung cấp hoặc nhóm khác. Vì vậy, ngay cả cam kết đầu ra cũng cần nêu điều kiện và phụ thuộc thay vì mặc định rằng mọi thứ nằm trong quyền kiểm soát của một nhóm.

### 2.4. Kết quả: thay đổi thực sự sau khi có đầu ra

Kết quả mô tả thay đổi ở người dùng, khách hàng, tổ chức hoặc hệ thống khi giải pháp được đưa vào sử dụng. Các dạng thường gặp gồm:

- **Hành vi:** nhiều người hoàn thành được tác vụ có ý nghĩa hơn.
- **Năng lực:** người dùng có thể tự xử lý việc trước đây cần hỗ trợ.
- **Trải nghiệm:** giảm thời gian chờ, giảm sai sót, tăng khả năng hiểu trạng thái.
- **Vận hành:** giảm thao tác lại, giảm sự cố hoặc tăng độ tin cậy của dịch vụ.
- **Kinh doanh:** cải thiện tỷ lệ gia hạn, chuyển đổi phù hợp hoặc khả năng phục vụ khách hàng.

Ví dụ: “Đã phát hành màn hình theo dõi yêu cầu” là đầu ra. “Người gửi ít phải hỏi bộ phận tài chính về trạng thái hơn” là kết quả mong muốn. “Có 500 lượt mở màn hình” cho biết mức sử dụng, nhưng chưa chứng minh người gửi hiểu thông tin hoặc bớt phải hỏi.

Một kết quả nên được diễn đạt với đủ các thành phần:

```text
Đối tượng nào + thay đổi điều gì + từ mức nào đến mức nào
+ trong khoảng thời gian nào + với điều kiện bảo vệ nào.
```

Ví dụ mục tiêu giả định:

> Trong tám tuần sau triển khai, giảm tỷ lệ hồ sơ hoàn ứng phải bổ sung thông tin của nhân viên thuộc phạm vi thử nghiệm từ 30% xuống không quá 15%, đồng thời không làm tăng đáng kể thời gian tạo một hồ sơ hợp lệ.

Đây là mục tiêu, không phải lời khẳng định rằng cải thiện chắc chắn sẽ xảy ra. Trước khi triển khai, nhóm còn phải xác định rõ “phải bổ sung”, “hồ sơ hợp lệ” và mức tăng thời gian nào được xem là đáng kể về mặt vận hành.

### 2.5. Tác động: ý nghĩa rộng hơn và bền vững của thay đổi

Tác động trả lời: nếu các kết quả đạt được và duy trì, người dùng, doanh nghiệp hoặc các bên liên quan được lợi hay chịu hại như thế nào?

Ví dụ:

- Nhân viên bớt bị gián đoạn vì thủ tục và được hoàn tiền thuận lợi hơn.
- Bộ phận tài chính có thêm năng lực cho kiểm soát chất lượng thay vì sửa lỗi nhập liệu.
- Doanh nghiệp phục vụ khối lượng công việc lớn hơn mà không tăng tương ứng gánh nặng vận hành.

Tác động thường cần thời gian dài hơn để quan sát và chịu ảnh hưởng của nhiều sáng kiến, nhưng **thời gian không phải tiêu chí duy nhất** để phân biệt với kết quả. Một thay đổi tồn tại lâu vẫn có thể chỉ là kết quả trung gian. Cần xem nó có giải thích được lợi ích hoặc hệ quả cuối cùng trong phạm vi đang xét hay chưa.

Tác động cũng không chỉ là doanh thu và không chỉ gồm mặt tích cực. Một luồng tự động hóa có thể giảm công việc cho một bộ phận nhưng đẩy thêm việc sang người dùng. Tăng mức sử dụng có thể đi cùng nhiều thông báo gây phiền. Đánh giá tác động phải nhìn cả lợi ích, chi phí, cách lợi ích được phân bổ và hệ quả ngoài dự kiến.

## 3. Sản phẩm mẫu: chuỗi giá trị và phiếu quyết định hoàn ứng

### 3.1. Tình huống minh họa

Toàn bộ dữ kiện trong tình huống dưới đây là **giả định phục vụ học tập**, không phải số liệu của một doanh nghiệp thực tế.

Một doanh nghiệp có 200 nhân viên thuộc phạm vi sử dụng công cụ hoàn ứng nội bộ. Trong giai đoạn nền, doanh nghiệp nhận 1.200 hồ sơ một tháng; 360 hồ sơ cần bổ sung ít nhất một lần vì thiếu hoặc sai thông tin. Nhân viên thường không biết cần chuẩn bị gì trước khi gửi. Bộ phận tài chính mất thời gian trao đổi lại.

Nhóm sản phẩm cân nhắc một luồng gửi yêu cầu có hướng dẫn và kiểm tra dữ liệu tại chỗ. Mục tiêu là giảm vòng sửa hồ sơ, không phải chỉ làm giao diện trông mới hơn.

| Tầng | Nội dung của sáng kiến | Điều cần theo dõi |
|---|---|---|
| Đầu vào | Hai kỹ sư, một nhà thiết kế, đầu mối tài chính bán thời gian, bốn tuần phát triển; dữ liệu hồ sơ đã được phép sử dụng | Năng lực thực có, chất lượng dữ liệu, chi phí phân bổ, phụ thuộc |
| Hoạt động | Xem mẫu hồ sơ lỗi; phỏng vấn nhân viên và người duyệt; thiết kế, thử nguyên mẫu; lập trình và triển khai | Đã tìm đúng nguyên nhân chưa, thử nghiệm có phản ánh tình huống thật không |
| Đầu ra | Luồng nhập có hướng dẫn, kiểm tra thông tin bắt buộc và thông báo lỗi dễ hiểu; tài liệu sử dụng; sự kiện đo lường | Luồng quan trọng hoạt động, đúng quyền truy cập, dữ liệu đo được ghi nhận |
| Kết quả gần | Nhân viên nhận ra lỗi và hoàn tất hồ sơ đúng ngay từ đầu; tỷ lệ phải bổ sung giảm | Tỷ lệ phải bổ sung, tỷ lệ gửi thành công, thời gian tạo hồ sơ |
| Kết quả tiếp theo | Người gửi và tài chính ít trao đổi lại; giảm thời gian xử lý sửa lỗi | Số vòng trao đổi và tổng thời gian thao tác lại |
| Tác động kỳ vọng | Bớt gián đoạn công việc, giải phóng năng lực vận hành và cải thiện trải nghiệm hoàn ứng | Thời gian thực sự được giải phóng, việc sử dụng năng lực đó, chi phí duy trì và phản hồi của các bên |

### 3.2. Viết rõ giả định ở từng mũi tên

Một chuỗi tốt phải nêu điều gì có thể khiến nó không xảy ra:

1. **Từ nguồn lực đến hoạt động:** đầu mối tài chính phải có thời gian tham gia; dữ liệu phải đủ để nhận diện nguyên nhân.
2. **Từ hoạt động đến đầu ra:** hiểu biết thu được phải được chuyển đúng vào thiết kế; nhóm phải xử lý được các trường hợp ngoại lệ quan trọng.
3. **Từ đầu ra đến kết quả gần:** nhân viên phải tiếp cận luồng mới; hướng dẫn phải dễ hiểu; các lỗi phổ biến phải có khả năng kiểm tra ngay khi nhập.
4. **Giữa các kết quả:** hồ sơ đúng hơn phải thực sự giảm trao đổi lại. Nếu người duyệt vẫn yêu cầu tài liệu ngoài quy định, lợi ích có thể nhỏ.
5. **Từ kết quả đến tác động:** thời gian giảm đi phải được giải phóng thật và dùng hữu ích, thay vì bị thay thế bởi một công việc phát sinh khác.

Đây là phần cốt lõi của một **lý thuyết thay đổi**: giải thích vì sao một can thiệp được kỳ vọng tạo ra thay đổi trong một bối cảnh cụ thể. Không cần mô hình phức tạp, nhưng cần đủ rõ để bằng chứng có thể ủng hộ hoặc bác bỏ từng mắt xích.

### 3.3. Có thể có nhiều đường đi và vòng phản hồi

Chuỗi năm tầng là cách đơn giản hóa, không phải quy trình tuyến tính bắt buộc. Ví dụ, bản phân tích hồ sơ là đầu ra của nghiên cứu và là đầu vào của thiết kế. Việc thử nguyên mẫu có thể khiến nhóm quay lại xác định vấn đề thay vì tiếp tục phát triển.

Một đầu ra cũng có thể tạo nhiều kết quả trái chiều: kiểm tra chặt hơn làm giảm hồ sơ thiếu thông tin nhưng làm một số người không gửi được. Ngược lại, một kết quả như giảm thao tác lại có thể cần đồng thời thay đổi giao diện, quy định và đào tạo người duyệt. Khi đó cần chỉ rõ phần đóng góp của sáng kiến thay vì gán toàn bộ kết quả cho một tính năng.

### 3.4. Sản phẩm bàn giao hoàn chỉnh: phiếu quyết định HA-01

Phiếu dưới đây nối vấn đề, kế hoạch, tiêu chí nghiệm thu và quyết định sau quan sát. Ngoài dữ kiện ở mục 3.1, **giả định thêm chỉ để hoàn thiện ca học tập**: tỷ lệ gửi thành công nền là 80% trên các lượt tạo hồ sơ đủ điều kiện đã kết thúc cửa sổ theo dõi; thời gian tạo hồ sơ thành công trung vị là 5 phút. Các ngưỡng bên dưới là lựa chọn minh họa của nhóm, không phải chuẩn ngành.

| Trường của phiếu HA-01 | Nội dung đã điền |
|---|---|
| Vấn đề và đối tượng | 200 nhân viên trong phạm vi; 360/1.200 hồ sơ một tháng phải bổ sung, làm gián đoạn công việc và tăng trao đổi với tài chính |
| Giả thuyết | Nếu thiếu hướng dẫn và lỗi nhập có quy tắc là nguyên nhân chính, hướng dẫn theo ngữ cảnh cùng kiểm tra sớm sẽ giúp người gửi tránh lỗi; cần xác minh bằng mẫu hồ sơ và quan sát tác vụ |
| Đầu vào và hoạt động | Hai kỹ sư, một nhà thiết kế, đầu mối tài chính bán thời gian, bốn tuần phát triển; nghiên cứu nguyên nhân, thử nguyên mẫu, xây dựng và kiểm thử luồng |
| Đầu ra nghiệm thu | Luồng nhập, hướng dẫn và quy tắc kiểm tra được tài chính xác nhận; thông báo lỗi chỉ rõ cách sửa; tài liệu sử dụng; nhật ký bắt đầu, gửi, yêu cầu bổ sung và phiên bản |
| Kết quả cần kiểm chứng | Với cohort gửi lần đầu trong tám tuần thử nghiệm, giảm tỷ lệ hồ sơ phải bổ sung từ 30% xuống không quá 15%; theo dõi mỗi hồ sơ đến quyết định đầu tiên hoặc hết 14 ngày sau gửi. Định nghĩa tử số, mẫu số và hồ sơ chưa có quyết định như mục 4.2 |
| Bảo vệ việc hoàn thành | Tỷ lệ gửi thành công không dưới 78%; đo số lượt tạo hồ sơ gửi thành công chia tổng lượt tạo đủ điều kiện, khử sự kiện ghi trùng bằng mã lượt tạo; mỗi lượt được theo dõi bảy ngày, lượt còn trong cửa sổ được báo riêng |
| Bảo vệ công sức và tính hợp lệ | Thời gian tạo hồ sơ thành công trung vị không quá 6 phút theo cùng quy ước đo; tỷ lệ lượt tạo hợp lệ nhưng bị chặn nhầm không quá 1% trên toàn bộ lượt tạo đủ điều kiện đã theo dõi đủ. Mỗi lượt chỉ tính một lần dù bị chặn nhiều lần; tài chính đối chiếu trường hợp bị chặn với quy định |
| Ngoại lệ nghiệp vụ | Với loại chứng từ đặc biệt chưa có quy tắc tự động đã xác nhận, cung cấp nhánh gửi để tài chính xem xét thủ công, gắn lý do và theo dõi riêng; không ép nhập dữ liệu sai để vượt kiểm tra |
| Trách nhiệm và lịch đọc | Người phụ trách sản phẩm tổng hợp sau tám tuần và chờ cohort cuối đủ thời hạn theo dõi đã chốt; tài chính xác minh lý do bổ sung/chặn nhầm, kỹ sư kiểm tra tính đầy đủ của nhật ký |
| Tác động kỳ vọng | Bớt gián đoạn, giải phóng năng lực vận hành; chỉ tính lợi ích ròng sau khi đo thời gian thao tác và chi phí, không đổi thành tuyên bố đã tiết kiệm tiền mặt |

Trong riêng ca HA-01, cửa sổ 14 ngày sau gửi là **giả định học tập được chốt trước thử nghiệm** theo chu kỳ duyệt nền. Hết cửa sổ mà chưa có quyết định thì vẫn báo là chưa biết, không tính là hồ sơ đúng; khi còn phần chưa biết đáng kể, không gọi tỷ lệ tạm là tỷ lệ cuối. Trong thực tế phải kiểm tra lại độ phù hợp của cửa sổ với vận hành, không sao chép máy móc mốc 14 ngày.

**Quy tắc ra quyết định đã thống nhất:**

| Điều kiện đọc kết quả | Quyết định | Hành động tiếp theo |
|---|---|---|
| Nhật ký thiếu, cohort chưa đủ thời hạn hoặc chưa kiểm tra được chỉ số bảo vệ | Chưa được tuyên bố đạt kết quả hoặc mở rộng | Sửa ghi nhận, đợi đủ quan sát; báo rõ phần chưa biết, không điền giá trị 0 thay dữ liệu thiếu |
| Dữ liệu đủ nhưng bất kỳ ngưỡng bảo vệ nào bị vi phạm | Không mở rộng; thu hẹp hoặc tạm tắt phần kiểm tra gây hại đã xác định | Kiểm tra từng nhóm và nhánh ngoại lệ, khắc phục rồi thử lại trong phạm vi kiểm soát |
| Dữ liệu đủ, bảo vệ đạt nhưng tỷ lệ bổ sung vẫn trên 15% | Chưa đạt kết quả mục tiêu | Kiểm tra nguyên nhân và cơ chế; thử hướng dẫn hoặc thay đổi quy trình khác thay vì chỉ thêm tính năng |
| Dữ liệu đủ, tỷ lệ bổ sung không quá 15%, bảo vệ đạt nhưng chỉ có so sánh trước/sau | Có tín hiệu tích cực, chưa quy kết toàn bộ mức giảm | Tiếp tục kiểm chứng bằng so sánh phù hợp và kiểm tra chi phí trước quyết định mở rộng |

**Ba tiêu chí nghiệm thu Given–When–Then:**

1. **Given** một nhân viên thiếu trường bắt buộc đã được xác nhận, **When** họ chọn gửi, **Then** luồng chỉ rõ trường thiếu và cách sửa, giữ nội dung đã nhập, ghi sự kiện kiểm tra; đây là nghiệm thu **đầu ra**, chưa phải bằng chứng tỷ lệ bổ sung đã giảm.
2. **Given** chứng từ thuộc nhánh ngoại lệ hợp lệ, **When** quy tắc tự động chưa xác định được, **Then** người gửi có đường chuyển tài chính xem xét với lý do và trạng thái rõ ràng; hồ sơ vẫn nằm trong báo cáo phạm vi, được phân đoạn riêng thay vì bị xóa để làm đẹp tỷ lệ.
3. **Given** bảng kết quả sau tám tuần có 165/1.100 hồ sơ cần bổ sung nhưng thiếu nhật ký lượt bắt đầu, **When** lập báo cáo ra quyết định, **Then** ghi “tỷ lệ quan sát 15%, giảm 15 điểm phần trăm so với nền; chưa xác minh bảo vệ, không mở rộng”, không ghi “đã chứng minh tác động”.

**Chạy ca từ đầu đến cuối:** nhóm lập chuỗi ở mục 3.1, kiểm chứng nguyên nhân, chỉ phát hành khi đầu ra và cách đo đạt nghiệm thu, rồi đọc cohort thử nghiệm. Trong thời gian thử nghiệm, một lỗi ghi nhận làm gián đoạn nhật ký lượt bắt đầu dù lịch sử hồ sơ đã gửi vẫn đầy đủ. Với dữ liệu sau triển khai 165/1.100 hồ sơ quan sát đầy đủ ở mục 4.3 nhưng nhật ký lượt bắt đầu chưa đủ, phiếu chốt **giữ phạm vi kiểm soát, chưa mở rộng** theo hàng đầu của bảng quyết định. Kỹ sư sửa nhật ký, tài chính rà soát nhánh bị chặn; sau khi có dữ liệu bảo vệ và thiết kế so sánh phù hợp, người phụ trách mới đánh giá lại. Đây là một quyết định hoàn chỉnh với dữ liệu chưa đủ, không phải ca thành công được dựng sẵn.

### 3.5. Vì sao thiết kế như vậy?

- **Tách nghiệm thu và hiệu quả:** nhóm kỹ thuật có thể xác nhận luồng hoạt động đúng ngay khi giao, nhưng tỷ lệ bổ sung cần quan sát hồ sơ; hai bằng chứng có thời điểm và ý nghĩa khác nhau.
- **Đo cả người không gửi được:** mẫu số lượt tạo giúp phát hiện việc giảm hồ sơ lỗi bằng cách chặn người dùng khỏi luồng. Chỉ nhìn hồ sơ đã gửi sẽ bỏ mất nhóm này.
- **Đặt ngưỡng trước khi xem số:** mức 78%, 6 phút và 1% buộc nhóm nói rõ điều kiện không mở rộng, tránh đổi thước đo sau khi thấy kết quả bất lợi. Trong thực tế phải thương lượng các ngưỡng theo nhu cầu vận hành.
- **Giữ nhánh ngoại lệ và giới hạn kết luận:** xử lý thủ công có kiểm soát bảo vệ hồ sơ hợp lệ ngoài quy tắc; phân đoạn riêng hỗ trợ học nguyên nhân mà không loại dữ liệu bất tiện. So sánh trước/sau chỉ hỗ trợ kết luận quan sát, chưa đủ cho tuyên bố nhân quả.

## 4. Đo đúng tầng và đọc đúng con số

### 4.1. Không gộp mọi thứ thành một bảng “thành tích”

Một bảng điều hành có thể chứa cả năm tầng, nhưng phải giữ vai trò khác nhau:

| Câu hỏi quản trị | Nhóm chỉ số phù hợp | Không được suy diễn thành |
|---|---|---|
| Có đủ nguồn lực không? | Ngân sách sử dụng, năng lực phân bổ | Sản phẩm đã tạo giá trị tương ứng với tiền chi |
| Công việc có tiến triển không? | Hoạt động đã thực hiện, các trở ngại | Càng nhiều hoạt động càng thành công |
| Đã giao đúng thứ cam kết chưa? | Phạm vi phát hành, tiêu chí nghiệm thu, độ ổn định | Người dùng đã giải quyết được vấn đề |
| Vấn đề có giảm không? | Hoàn thành tác vụ, sai sót, thời gian, hành vi có ý nghĩa | Mọi thay đổi đều do tính năng gây ra |
| Lợi ích có đáng chi phí không? | Năng lực giải phóng, giá trị cho người dùng, hiệu quả kinh doanh, tác dụng phụ | Một chỉ số tốt đại diện cho mọi bên liên quan |

Số liệu đầu ra vẫn cần thiết. Nếu không biết ai được tiếp cận phiên bản nào, nhóm khó giải thích kết quả. Sai lầm nằm ở việc dừng tại đầu ra rồi kết luận sáng kiến thành công.

### 4.2. Định nghĩa chỉ số trước khi chọn mục tiêu

Với chỉ số “tỷ lệ hồ sơ phải bổ sung”, nhóm cần thống nhất ít nhất:

| Thành phần | Định nghĩa minh họa |
|---|---|
| Đơn vị đo | Một hồ sơ hoàn ứng được gửi lần đầu, không phải một lượt sửa |
| Tử số | Số hồ sơ trong nhóm quan sát có ít nhất một lần bị yêu cầu bổ sung vì thiếu hoặc sai thông tin |
| Mẫu số | Tổng hồ sơ gửi lần đầu đủ điều kiện trong cùng nhóm quan sát |
| Phạm vi | Nhân viên, loại hồ sơ và phòng ban nằm trong thử nghiệm |
| Mốc bắt đầu | Thời điểm gửi lần đầu, không phải thời điểm được duyệt |
| Thời gian quan sát | Theo dõi mỗi hồ sơ đến quyết định đầu tiên hoặc đến hết thời hạn quan sát đã thống nhất |
| Loại trừ | Hồ sơ thử nghiệm và hồ sơ trùng, được loại theo quy tắc công bố trước |
| Trường hợp chưa biết | Báo riêng tỷ lệ hồ sơ chưa có quyết định; không tự coi chúng là hồ sơ đúng |
| Nguồn dữ liệu | Nhật ký gửi hồ sơ và lịch sử yêu cầu bổ sung đã kiểm tra chất lượng |
| Cách chia nhóm | Loại hồ sơ, phòng ban, người dùng mới/cũ và phiên bản sử dụng khi cần |

Nếu có nhiều hồ sơ chưa có quyết định, chưa thể đọc tỷ lệ tạm thời như kết quả cuối cùng. Cần chờ cửa sổ theo dõi đủ dài hoặc báo rõ phần chưa quan sát được. Chỉ lấy những hồ sơ đã xử lý có thể làm nhóm chậm nhất biến mất khỏi phân tích.

Mỗi hồ sơ cần bổ sung ba lần chỉ được tính một lần trong chỉ số trên. Nếu muốn biết mức độ lặp lại, dùng thêm “số vòng bổ sung trên mỗi hồ sơ”, thay vì đổi tử số giữa các kỳ.

### 4.3. Ví dụ tính tỷ lệ và mức cải thiện

Giả sử dữ liệu đã được quan sát đầy đủ theo cùng định nghĩa:

- Giai đoạn nền: 360 trên 1.200 hồ sơ phải bổ sung.
- Giai đoạn sau triển khai: 165 trên 1.100 hồ sơ phải bổ sung.

```text
Tỷ lệ nền = 360 / 1.200 = 30%
Tỷ lệ sau = 165 / 1.100 = 15%

Chênh lệch tuyệt đối = 15% - 30% = -15 điểm phần trăm
Mức giảm tương đối = (30% - 15%) / 30% = 50%
```

Không nên viết “giảm 15%” nếu ý muốn nói giảm từ 30% xuống 15%, vì người đọc có thể hiểu là giảm tương đối 15%. Cũng không nên chỉ so sánh 360 với 165 vì tổng số hồ sơ giữa hai kỳ khác nhau.

Cách báo cáo phù hợp ở thời điểm này:

> Tỷ lệ hồ sơ phải bổ sung quan sát được giảm từ 30% xuống 15%, tương đương 15 điểm phần trăm. Đây là so sánh trước và sau; chưa đủ để kết luận toàn bộ mức giảm do luồng mới tạo ra.

### 4.4. Từ kết quả đến giá trị: phải ghi rõ giả định

Tiếp tục ví dụ, giả sử mỗi hồ sơ cần bổ sung làm phát sinh trung bình tám phút thao tác của bộ phận tài chính. Đây là **thời gian lao động thực hiện**, không phải thời gian lịch chờ duyệt.

Để minh họa lợi ích ở cùng quy mô 1.200 hồ sơ mỗi tháng, nhóm ước tính:

```text
Số hồ sơ phải bổ sung ở mức nền = 1.200 × 30% = 360
Số hồ sơ phải bổ sung nếu đạt 15% = 1.200 × 15% = 180
Số hồ sơ tránh phải bổ sung = 360 - 180 = 180

Thời gian có thể giải phóng = 180 × 8 phút = 1.440 phút = 24 giờ/tháng
```

Đây là ước tính **chuẩn hóa về cùng khối lượng**, không phải lấy trực tiếp chênh lệch 360 và 165 của hai kỳ. Ước tính giả định khối lượng và cơ cấu hồ sơ tương đương, thời gian thao tác lại trung bình vẫn là tám phút, và mức tỷ lệ mới có thể duy trì.

Nếu dùng chi phí lao động phân bổ giả định 180.000 đồng/giờ:

```text
Giá trị năng lực lao động ước tính = 24 × 180.000 = 4.320.000 đồng/tháng
```

Không được gọi ngay 4,32 triệu đồng là “tiền đã tiết kiệm” hoặc “lợi nhuận tăng thêm”. Nếu tiền lương không đổi, đó có thể là năng lực phục vụ được giải phóng chứ chưa phải khoản tiền mặt giảm chi. Còn phải kiểm tra thời gian đó có dùng hữu ích không, chi phí xây dựng và vận hành bao nhiêu, có công việc nào bị chuyển sang nhân viên không, và mức cải thiện thực sự do sáng kiến đóng góp là bao nhiêu.

Đặc biệt, không lấy thời gian chờ duyệt trung vị nhân với số hồ sơ để tính tổng giờ lao động tiết kiệm. Thời gian chờ và thời gian thao tác khác nhau; trung vị cũng không phải giá trị dùng để suy ra tổng thời gian theo phép nhân đó.

### 4.5. Kết hợp chỉ số kết quả với chỉ số bảo vệ

Một chỉ số bảo vệ giúp phát hiện khi cải thiện mục tiêu chính đang gây hại ở nơi khác. Với luồng hoàn ứng:

- **Kết quả chính:** tỷ lệ hồ sơ phải bổ sung.
- **Tín hiệu cơ chế:** tỷ lệ lỗi phổ biến được người gửi sửa trước khi gửi lần đầu.
- **Chỉ số bảo vệ:** tỷ lệ gửi thành công, thời gian tạo hồ sơ, số yêu cầu hỗ trợ do bị chặn, lỗi kiểm tra nhầm trường hợp hợp lệ.
- **Chỉ số vận hành:** sự cố, độ trễ và chất lượng ghi nhận dữ liệu.

Nếu hệ thống chặn nhiều người đến mức họ không gửi được, tỷ lệ bổ sung có thể đẹp lên trong khi sản phẩm tệ đi. Vì vậy phải xem cả những người bắt đầu nhưng bỏ dở, không chỉ những người đã gửi thành công.

Một ngưỡng bảo vệ cần có cách đo và cách xử lý rõ ràng trước khi đọc kết quả. “Không làm trải nghiệm xấu đi” là ý định tốt nhưng chưa đủ để quyết định có tiếp tục triển khai hay không.

### 4.6. Chỉ số sớm và chỉ số muộn không đồng nghĩa với đầu ra và tác động

“Sớm” và “muộn” là vị trí tương đối trong một chuỗi, không phải tên khác của các tầng:

- Việc sử dụng đúng chức năng có thể là kết quả gần và là tín hiệu sớm cho giảm sai sót.
- Giảm sai sót có thể là kết quả muộn hơn, đồng thời là tín hiệu sớm cho giảm gánh nặng vận hành.
- Việc phát hành đúng ngày là một mốc đầu ra sớm, nhưng bản thân nó chưa phải tín hiệu đáng tin về lợi ích cho người dùng.

Muốn dùng một chỉ số sớm làm đại diện, cần kiểm tra quan hệ giữa nó và kết quả quan trọng. Tăng lượt mở hướng dẫn không luôn tốt: có thể hướng dẫn hữu ích hơn, cũng có thể luồng nhập khó hiểu hơn khiến người dùng phải mở liên tục.

## 5. Sử dụng chuỗi này trong công việc quản lý sản phẩm

### 5.1. Xác định vấn đề và định vị sản phẩm

Khi mô tả vấn đề, hãy bắt đầu bằng tình huống và khó khăn của một nhóm người, không bắt đầu bằng tính năng còn thiếu.

- Mô tả yếu: “Sản phẩm chưa có kiểm tra dữ liệu tự động.”
- Mô tả rõ hơn: “Nhân viên không biết hồ sơ cần gì trước khi gửi, khiến nhiều hồ sơ phải bổ sung và công việc bị gián đoạn.”

Từ đó, định vị sản phẩm bằng lợi ích có căn cứ. “Giúp nhân viên chuẩn bị hồ sơ đúng ngay từ đầu” có ý nghĩa với người dùng hơn “có thêm bảy quy tắc kiểm tra”. Tuy nhiên, khi kết quả chưa được xác nhận, lợi ích này là lời hứa cần kiểm chứng, không phải tuyên bố đã đạt được.

### 5.2. Kiểm chứng giả thuyết

Mỗi hoạt động nghiên cứu hoặc thử nghiệm nên giảm một điều chưa chắc chắn trong chuỗi:

| Điều chưa chắc | Việc kiểm chứng có thể thực hiện | Kết luận chưa được phép rút ra |
|---|---|---|
| Thiếu hướng dẫn có phải nguyên nhân chính không? | Đọc mẫu hồ sơ, quan sát người gửi và hỏi người duyệt | Người dùng nói thích tính năng nên tỷ lệ lỗi sẽ giảm |
| Người gửi có hiểu hướng dẫn không? | Cho người dùng thực hiện tác vụ với nguyên mẫu, quan sát lỗi | Hoàn thành trên nguyên mẫu đồng nghĩa với thành công ngoài thực tế |
| Luồng mới có giảm bổ sung không? | Thử nghiệm có nhóm so sánh phù hợp, theo dõi kết quả và chỉ số bảo vệ | So sánh trước/sau là đủ chứng minh nhân quả |
| Có giải phóng năng lực vận hành không? | Đo thời gian thao tác thực và cách công việc được phân bổ lại | Giảm thời gian chờ nghĩa là giảm chi phí lao động cùng mức |

Hoạt động thử nghiệm tạo ra dữ liệu và kết luận có mức độ tin cậy nhất định. Giá trị của nó là giúp ra quyết định tốt hơn, kể cả khi kết luận là không nên làm tính năng ban đầu.

### 5.3. Ưu tiên tính năng theo đóng góp dự kiến

So sánh các phương án bằng đường đi tới kết quả, mức bằng chứng và chi phí, thay vì chỉ bằng số lượng người đề nghị hoặc độ hấp dẫn của giao diện.

Trong ví dụ hoàn ứng, nhóm có thể cân nhắc:

- Hướng dẫn ngắn trước khi gửi, nếu nguyên nhân chính là không biết yêu cầu.
- Kiểm tra dữ liệu tại chỗ, nếu nhiều lỗi có quy tắc xác định được.
- Sửa quy định và cách phản hồi của người duyệt, nếu yêu cầu giữa các phòng ban không thống nhất.

Cả ba có thể hướng tới cùng kết quả nhưng dùng nguồn lực khác nhau. Một sửa đổi quy trình nhỏ có thể đáng làm hơn một tính năng lớn nếu bằng chứng chỉ ra đó là nguyên nhân chính. Không cần bảo vệ giải pháp đã chọn khi dữ liệu đã làm suy yếu mắt xích quan trọng.

### 5.4. Lập lộ trình có cả giao hàng và kiểm chứng

Lộ trình chỉ ghi “tháng này làm màn hình A, tháng sau làm chức năng B” cho biết đầu ra dự kiến nhưng chưa giải thích lý do. Một mục lộ trình đầy đủ hơn có thể ghi:

```text
Vấn đề: Nhiều hồ sơ phải bổ sung vì người gửi không biết yêu cầu.
Kết quả mong muốn: Giảm tỷ lệ phải bổ sung, không tăng rào cản gửi hồ sơ.
Giả thuyết: Hướng dẫn theo ngữ cảnh và kiểm tra sớm giúp tránh lỗi phổ biến.
Phạm vi đầu ra ban đầu: Luồng gửi mới cho các loại hồ sơ được chọn.
Điều kiện học: Có nhóm quan sát, dữ liệu nền và theo dõi hồ sơ đủ thời gian.
Điểm quyết định: Mở rộng, điều chỉnh hoặc dừng theo bằng chứng và chỉ số bảo vệ.
```

Trong giai đoạn chưa có dữ liệu tốt, mốc đầu ra như “thiết lập ghi nhận sự kiện và xác minh định nghĩa” vẫn hợp lý. Cần nói đúng đó là điều kiện để đo hoặc một cam kết giao hàng, không đổi tên nó thành kết quả để làm mục tiêu có vẻ định hướng giá trị hơn.

### 5.5. Tổ chức ra mắt và đánh giá sau ra mắt

“Đã phát hành” đánh dấu một đầu ra. Để có cơ hội đạt kết quả, người dùng còn phải biết, tiếp cận và sử dụng được giải pháp trong bối cảnh thật. Kế hoạch ra mắt cần quan tâm quyền truy cập, hướng dẫn, hỗ trợ, phạm vi triển khai và khả năng thu hồi khi có vấn đề.

Sau ra mắt, báo cáo nên tách:

1. **Đã giao:** phạm vi nào đã hoạt động và ai được tiếp cận.
2. **Đã quan sát:** hành vi, lỗi và trải nghiệm thay đổi ra sao.
3. **Còn chưa biết:** dữ liệu thiếu, thời gian theo dõi ngắn, tác động dài hơn hoặc yếu tố gây nhiễu.
4. **Quyết định:** tiếp tục, mở rộng, điều chỉnh hay dừng; điều kiện nào khiến quyết định thay đổi.

Đạt đầu ra mà chưa đạt kết quả là lúc cần điều tra cơ chế, không phải lập tức giao thêm đầu ra. Kết quả xấu cũng không tự động có nghĩa nhóm thực hiện kém: giả thuyết có thể sai, nhóm người dùng chưa phù hợp hoặc có biến động ngoài sản phẩm.

## 6. Phân biệt đóng góp với quy kết nhân quả

Chuỗi logic cho biết vì sao nhóm kỳ vọng có hiệu quả. Để nói giải pháp **gây ra** hiệu quả, cần cân nhắc điều gì sẽ xảy ra nếu không có giải pháp, thường gọi là kịch bản đối chứng.

Trong ví dụ, tỷ lệ phải bổ sung có thể giảm vì:

- Công cụ mới thực sự giúp người gửi tránh lỗi.
- Quy định hoàn ứng được đơn giản hóa cùng lúc.
- Tháng sau có nhiều loại hồ sơ đơn giản hơn.
- Người duyệt thay đổi cách ghi nhận yêu cầu bổ sung.
- Nhóm sử dụng mới có nhiều nhân viên giàu kinh nghiệm hơn.

Nếu mọi yếu tố này thay đổi đồng thời, chỉ nhìn trước/sau không tách được đóng góp của tính năng.

Khi phù hợp và khả thi, nhóm có thể triển khai thử nghiệm với phân bổ ngẫu nhiên và nhóm so sánh. Cần chọn đơn vị phân bổ đúng: nếu nhân viên trong cùng phòng ban chia sẻ cách làm hoặc người duyệt xử lý cả hai nhóm, phân bổ từng cá nhân có thể tạo ảnh hưởng chéo. Thời gian theo dõi phải đủ để hồ sơ có kết quả; quy mô thử nghiệm phải được cân nhắc theo độ biến động và mức thay đổi cần phát hiện.

Nếu không thể có thử nghiệm tốt, vẫn có thể dùng nhóm so sánh hợp lý, phân tích xu hướng trước đó, phân đoạn dữ liệu và bằng chứng quan sát. Khi đó phải nêu rõ giới hạn, tránh trình bày độ chắc chắn cao hơn thiết kế đo lường cho phép. Chưa chứng minh được nhân quả không đồng nghĩa với việc kết quả quan sát vô dụng; nó chỉ giới hạn điều nhóm có thể kết luận.

Tương tự, không nên bắt một nhóm nhỏ chịu trách nhiệm duy nhất về tác động rộng như lợi nhuận toàn công ty. Nhóm cần chịu trách nhiệm về chất lượng đầu ra, lập luận tác động, kiểm chứng kết quả trong phạm vi ảnh hưởng và phản ứng với bằng chứng. Những tác động chung cần có trách nhiệm phối hợp giữa các nhóm liên quan.

## Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân / hệ quả | Cách sửa cụ thể |
|---|---|---|
| “Kết quả quý này: phát hành ba tính năng” | Đang báo đầu ra dưới tên kết quả; giao đủ vẫn có thể không giải quyết vấn đề | Giữ ba tính năng ở phần giao hàng; viết riêng “giảm tỷ lệ phải bổ sung” và báo dữ liệu thực tế so với mục tiêu |
| “Làm 20 cuộc phỏng vấn nên đã xác thực nhu cầu” | Lấy khối lượng hoạt động thay cho bằng chứng; mẫu có thể không phản ánh nhóm cần phục vụ | Báo vấn đề quan sát được, tần suất trong mẫu, trường hợp trái chiều và giới hạn mẫu; không dùng số cuộc làm tiêu chí xác thực |
| “Số người dùng tăng nên giá trị tăng” | Chưa biết họ có đạt mục đích hay được thu hút đúng cách không; tăng đăng ký có thể không tạo sử dụng hữu ích | Bổ sung tỷ lệ hoàn thành tác vụ có ý nghĩa và giữ chân phù hợp, kèm chỉ số bảo vệ; tách tăng tiếp cận khỏi đạt lợi ích |
| “Thời gian trên ứng dụng càng cao càng tốt” | Nhầm tương tác với hiệu quả; người dùng có thể đang mất thời gian vì luồng khó hiểu | Đo hoàn thành đúng hồ sơ cùng thời gian tác vụ; hoàn thành nhanh hơn với chất lượng giữ nguyên có thể tốt hơn ở ứng dụng hoàn ứng |
| “Tăng tỷ lệ hoàn tất là tác động cuối cùng” | Bỏ qua các mắt xích trung gian; hoàn tất vẫn có thể dẫn tới hồ sơ sai hoặc tăng công việc phía sau | Ghi hoàn tất ở tầng kết quả trong phạm vi này, nối với giảm thao tác lại và xác minh lợi ích cho cả người gửi lẫn tài chính |
| “Tác động chỉ có thể đo sau nhiều năm” | Đồng nhất tầng logic với thời gian, khiến nhóm không đo lợi ích có thể quan sát sớm | Chọn thời hạn phù hợp từng mắt xích; báo riêng tín hiệu sớm, lợi ích đã xác nhận và lợi ích dài hạn chưa quan sát |
| “Đã đo outcome thì không cần theo dõi output” | Thiếu thông tin về ai dùng phiên bản nào và chất lượng can thiệp; không giải thích được kết quả xấu | Giữ dữ liệu phiên bản, phạm vi tiếp cận và nghiệm thu luồng cạnh tỷ lệ bổ sung, nhưng không cộng chúng thành một điểm thành công |
| “Chỉ số sau ra mắt tốt hơn nên tính năng gây ra toàn bộ cải thiện” | Bỏ qua quy định thay đổi đồng thời và khác biệt cơ cấu hồ sơ; thổi phồng đóng góp | Nêu thiết kế so sánh và yếu tố gây nhiễu; đổi “tính năng làm giảm 15 điểm phần trăm” thành “quan sát giảm 15 điểm phần trăm, chưa quy kết toàn bộ” |
| “Một chỉ số tốt là đủ để mở rộng” | Chỉ nhìn mẫu số hồ sơ đã gửi có thể che người bị chặn và chi phí chuyển sang nhóm khác | Đọc phễu bắt đầu–gửi thành công, phân đoạn ngoại lệ, ngưỡng bảo vệ và chi phí; không mở rộng khi chưa kiểm tra được chúng |

Một phép thử nhanh khi đọc mục tiêu là hỏi liên tiếp:

- Nếu thực hiện xong việc này nhưng người dùng không thay đổi gì, mục tiêu vẫn được tính là đạt không? Nếu có, nhiều khả năng đó là hoạt động hoặc đầu ra.
- Nếu chỉ số này tăng, có tình huống nào người dùng vẫn tệ đi không? Nếu có, cần hiểu cơ chế và bổ sung chỉ số bảo vệ.
- Ai được lợi, ai có thể phải làm thêm việc và bằng chứng nào cho thấy lợi ích là thật?

## Bài thực hành

Các bài dùng dữ liệu giả định độc lập; không cộng các mẫu giữa các bài. Bài 1 luyện phân loại, bài 2 thiết kế mục tiêu, bài 3 xử lý chỉ số trái chiều, bài 4 tổng hợp kế hoạch đo và quyết định.

### Bài 1. Phân loại có ranh giới

Tiếp tục xét **nhóm cải thiện luồng hoàn ứng** ở tình huống giả định trên. Phân loại các phát biểu sau theo đầu vào, hoạt động, đầu ra, kết quả hoặc tác động. Với phát biểu còn mơ hồ, nêu thông tin cần làm rõ.

1. Nhóm được phân bổ hai kỹ sư trong bốn tuần.
2. Nhóm quan sát nhân viên tạo hồ sơ và phỏng vấn người duyệt.
3. Một bản tổng hợp năm nguyên nhân lỗi phổ biến đã được hoàn thành.
4. Luồng gửi mới đã được phát hành cho phạm vi thử nghiệm.
5. Tỷ lệ hồ sơ phải bổ sung giảm từ 30% xuống 15% trong dữ liệu quan sát đầy đủ.
6. Người gửi ít phải liên hệ tài chính để hỏi cách bổ sung hơn.
7. Phần năng lực vận hành được giải phóng được dùng cho kiểm tra các hồ sơ rủi ro cao, thay vì phải tăng ca để xử lý cùng khối lượng.
8. Số lượt mở trang hướng dẫn tăng gấp đôi.

### Bài 2. Viết lại mục tiêu giao hàng

Một nhóm phục vụ 200 nhân viên, có mức nền 360/1.200 hồ sơ phải bổ sung (30%), tỷ lệ gửi thành công 80% và thời gian tạo hồ sơ trung vị 5 phút. Kế hoạch thử nghiệm kéo dài tám tuần, nhóm muốn đạt tỷ lệ bổ sung không quá 15%. Mục tiêu hiện tại:

> Trong quý này, hoàn thành trang hướng dẫn, thêm kiểm tra tự động và tổ chức hai buổi đào tạo.

Hãy viết lại thành:

- Một kết quả mong muốn có đối tượng, chỉ số, mức nền, mục tiêu và thời hạn.
- Hai chỉ số bảo vệ có ngưỡng cụ thể tự đề xuất và lý do; không chấp nhận chỉ viết “không làm xấu trải nghiệm”.
- Danh sách đầu ra dự kiến được tách riêng, không bảo đảm rằng các đầu ra ấy chắc chắn tạo ra kết quả.
- Một giả định quan trọng cần kiểm chứng trước khi đầu tư toàn bộ.

### Bài 3. Quyết định khi chỉ số trái chiều

Nhóm đã phát hành đúng lịch. Tỷ lệ hồ sơ phải bổ sung giảm, nhưng tỷ lệ nhân viên bắt đầu rồi bỏ dở tăng và yêu cầu hỗ trợ vì bị chặn cũng tăng. Người quản lý đề nghị mở rộng vì “chỉ số chính đã đẹp hơn”.

Hai cohort đều đã đủ thời hạn theo dõi và khử trùng lượt tạo. Trước triển khai có 1.000 lượt tạo, 900 lượt gửi thành công, 270 hồ sơ phải bổ sung và 10 yêu cầu hỗ trợ do bị chặn; sau triển khai có 1.000 lượt tạo, 700 lượt gửi thành công, 105 hồ sơ phải bổ sung và 60 yêu cầu hỗ trợ do bị chặn. Giả sử mỗi lượt gửi thành công tạo một hồ sơ. Chưa có bằng chứng đối chứng; chưa xác nhận vì sao người dùng bị chặn.

Hãy tính tỷ lệ bổ sung và tỷ lệ gửi thành công từng kỳ, viết kết luận hai câu về việc mở rộng, rồi nêu hai việc cần làm trước khi mở rộng. Không giả định rằng nguyên nhân chắc chắn là kiểm tra dữ liệu quá chặt khi chưa xem bằng chứng.

### Bài 4. Thiết kế gói đo và phiếu quyết định

Một luồng cấp lại thẻ thư viện phục vụ 500 thành viên. Ở cohort nền đã theo dõi đủ, 120/600 yêu cầu phải sửa dữ liệu. Sau khi phát hành hướng dẫn mới, 50/400 yêu cầu đã có quyết định phải sửa, nhưng còn 100 yêu cầu chưa có quyết định trong cùng cohort 500 yêu cầu gửi lần đầu. Cùng lúc thư viện đơn giản hóa quy định xác minh. Chưa đo thời gian nhân viên xử lý hay phần việc chuyển sang thành viên. Mục tiêu đã chốt là tỷ lệ phải sửa không quá 15%; chưa chốt chỉ số bảo vệ.

Nộp một phiếu ngắn gồm: (a) chuỗi năm tầng với ít nhất một giả định nối tầng; (b) định nghĩa tử số, mẫu số và cách xử lý 100 yêu cầu chưa có quyết định; (c) tính tỷ lệ nền, tỷ lệ tạm trên số đã xử lý và khoảng tỷ lệ có thể xảy ra của cohort sau; (d) hai chỉ số bảo vệ có mẫu số/cách đo; (e) quyết định hiện tại và hai bằng chứng cần thêm. Không tự gán thời gian lao động tiết kiệm hoặc coi dữ liệu tạm là kết quả cuối.

### Đáp án gợi ý bài thực hành

<details>
<summary>Mở đáp án bài 1–4 sau khi tự làm</summary>

**Bài 1. Phân loại có ranh giới**

1. Đầu vào: năng lực và thời gian được phân bổ.
2. Hoạt động: các việc nghiên cứu thực hiện.
3. Đầu ra của hoạt động nghiên cứu. Bản tổng hợp này tiếp tục làm đầu vào cho thiết kế trong bước sau.
4. Đầu ra: giải pháp đã được cung cấp; chưa biết người dùng có đạt mục đích tốt hơn không.
5. Kết quả quan sát được về chất lượng hồ sơ. Mức giảm chưa tự chứng minh quan hệ nhân quả với luồng mới.
6. Kết quả về hành vi và gánh nặng trao đổi, cần định nghĩa cách đo.
7. Có thể là bằng chứng hướng tới tác động vận hành trong phạm vi sáng kiến: năng lực thực sự được dùng hữu ích và giảm gánh nặng tăng ca. Cần kiểm tra số giờ, chất lượng kiểm tra, chi phí và các yếu tố khác trước khi kết luận lợi ích ròng.
8. Tín hiệu sử dụng, thường là một kết quả hành vi gần trong phạm vi này; chưa rõ chiều tốt/xấu. Cần biết ai mở, mở để làm gì, họ có hiểu hơn và hoàn thành việc tốt hơn không. Không gọi mức tăng này là giá trị chỉ vì con số lớn hơn.

**Bài 2. Viết lại mục tiêu giao hàng, một phương án**

> Trong tám tuần sau triển khai thử nghiệm, giảm tỷ lệ hồ sơ cần bổ sung thông tin của 200 nhân viên thuộc phạm vi từ mức nền 30% xuống không quá 15%. Theo dõi đầy đủ cả hồ sơ chưa có quyết định. Giữ tỷ lệ gửi thành công ít nhất 78% và thời gian tạo hồ sơ thành công trung vị không quá 6 phút, theo cùng định nghĩa và cửa sổ quan sát giữa hai kỳ.

Hai ngưỡng minh họa cho phép giảm tối đa 2 điểm phần trăm ở tỷ lệ gửi và tăng tối đa 1 phút so với nền; nhóm phải xác nhận mức đánh đổi này với vận hành trước thử nghiệm. Chúng bảo vệ khả năng gửi và công sức của người dùng, không phải quy luật chung. Cần theo dõi cả người bỏ dở vì trung vị của nhóm gửi thành công có thể che người gặp khó nhất.

Đầu ra dự kiến có thể là hướng dẫn theo ngữ cảnh, kiểm tra dữ liệu và tài liệu đào tạo. Giả định cần kiểm chứng: phần lớn hồ sơ phải bổ sung xuất phát từ việc người gửi không hiểu hoặc không nhận ra lỗi có thể kiểm tra ngay, thay vì từ quy định mâu thuẫn giữa các đơn vị. Các mức 30% và 15% thuộc tình huống giả định, không phải chuẩn chung cho mọi sản phẩm.

**Bài 3. Quyết định khi chỉ số trái chiều**

- Tỷ lệ bổ sung: trước là 270/900 = 30%; sau là 105/700 = 15%, giảm 15 điểm phần trăm. Không chia số hồ sơ bổ sung cho lượt tạo chưa gửi vì đó là chỉ số khác.
- Tỷ lệ gửi thành công: trước là 900/1.000 = 90%; sau là 700/1.000 = 70%, giảm 20 điểm phần trăm; tỷ lệ không gửi tương ứng tăng từ 10% lên 30%. Yêu cầu hỗ trợ do bị chặn tăng từ 10 lên 60 nhưng không nhất thiết là 60 người khác nhau.
- Kết luận hai câu: “Chỉ số bổ sung tốt lên trong số hồ sơ đã gửi, nhưng khả năng gửi giảm mạnh và hỗ trợ tăng nên chưa thể coi là thành công. Chưa mở rộng; cần kiểm tra cơ chế và bảo vệ người dùng trong phạm vi thử nghiệm.”

Tỷ lệ bổ sung có thể giảm vì một phần người dùng không gửi được và bị loại khỏi mẫu số hồ sơ đã gửi. Cần xem phễu từ bắt đầu đến gửi thành công, phân đoạn theo loại lỗi và người dùng; sau đó kiểm tra trường hợp bị chặn, đối chiếu với quy định và quan sát người dùng để tìm nguyên nhân. Trước khi mở rộng, cần đánh giá cả chỉ số bảo vệ, điều chỉnh phần gây cản trở nếu được xác nhận và thu thập thêm bằng chứng trong phạm vi kiểm soát được. Việc giao hàng đúng lịch không thay thế được các bước này.

**Bài 4. Thiết kế gói đo và phiếu quyết định**

- **Chuỗi:** thời gian nhân viên và dữ liệu yêu cầu → quan sát lỗi, thiết kế và thử hướng dẫn → hướng dẫn mới được phát hành → thành viên nộp đúng hơn, giảm yêu cầu phải sửa → bớt gián đoạn và giải phóng năng lực xử lý. Giả định nối đầu ra–kết quả là thành viên đọc, hiểu và làm được theo hướng dẫn; giả định nối kết quả–tác động là giảm sửa thực sự giảm thao tác chứ không đẩy việc sang thành viên.
- **Định nghĩa:** tử số là yêu cầu gửi lần đầu có ít nhất một lần phải sửa dữ liệu; mẫu số là toàn bộ yêu cầu gửi lần đầu đủ điều kiện trong cohort 500 yêu cầu. Chốt thời hạn theo dõi dựa trên chu kỳ xử lý, báo riêng 100/500 = 20% chưa có quyết định; không loại chúng rồi gọi tỷ lệ còn lại là tỷ lệ cuối.
- **Tính toán:** nền 120/600 = 20%; tỷ lệ tạm trên 400 đã có quyết định là 50/400 = 12,5%. Nếu không hồ sơ chờ nào phải sửa, tỷ lệ cuối là 50/500 = 10%; nếu cả 100 đều phải sửa, tỷ lệ là 150/500 = 30%. Khoảng 10%–30% là biên theo dữ liệu còn thiếu, không phải khoảng tin cậy thống kê. Khoảng này chứa cả mức đạt lẫn không đạt mục tiêu 15%, nên chưa kết luận.
- **Bảo vệ:** tỷ lệ gửi thành công = lượt tạo gửi được trong cửa sổ cố định / tổng lượt tạo đủ điều kiện đã theo dõi đủ, khử ghi trùng; đo thêm tổng thời gian thao tác của nhân viên và thành viên trên mỗi yêu cầu bằng quan sát mẫu tác vụ cùng quy ước giữa các kỳ. Chốt ngưỡng trước vòng thử tiếp theo, không chọn ngưỡng để hợp thức hóa số vừa thấy.
- **Quyết định:** chưa mở rộng hoặc công bố đạt kết quả. Cần (1) theo dõi đủ 100 yêu cầu và bổ sung dữ liệu phễu/công sức để đọc chỉ số bảo vệ, (2) một thiết kế so sánh phù hợp hoặc phân tích thay đổi quy định để tách đóng góp của hướng dẫn. Giảm sửa quan sát được chưa chứng minh nhân quả, và chưa có dữ liệu để quy ra giờ lao động hay tiền tiết kiệm.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao một bản tổng hợp nghiên cứu có thể là đầu ra của nhóm này nhưng là đầu vào của nhóm khác?
2. “Đã phát hành” và “người dùng ít phải hỏi hỗ trợ” khác nhau ở tầng nào và cần loại bằng chứng nào?
3. Mũi tên từ đầu ra đến kết quả trong chuỗi giá trị thực sự khẳng định điều gì? Điều gì xảy ra nếu giả định tại đó sai?
4. Chỉ số sớm có luôn là đầu ra, còn chỉ số muộn có luôn là tác động không? Vì sao?
5. Tại sao không được loại hồ sơ chưa có quyết định khỏi báo cáo rồi tuyên bố tỷ lệ bổ sung cuối cùng đã giảm?
6. Vì sao 24 giờ năng lực vận hành được giải phóng không tự động bằng 24 giờ tiền lương tiết kiệm?
7. Khi tỷ lệ bỏ dở tăng nhưng tỷ lệ hồ sơ đã gửi phải bổ sung giảm, cần đặt câu hỏi gì về mẫu số và tác dụng phụ?

<details>
<summary>Mở đáp án câu hỏi tự kiểm tra 1–7</summary>

1. **Nhãn phụ thuộc ranh giới phân tích.** Nghiên cứu tạo ra bản tổng hợp nên đó là đầu ra của hoạt động nghiên cứu; nhóm thiết kế dùng nó để làm việc tiếp nên xem là đầu vào. Cần nêu rõ nhóm, can thiệp và giai đoạn trước khi phân loại.
2. **Phát hành là đầu ra, giảm hỏi hỗ trợ là kết quả.** Bản phát hành cần bằng chứng nghiệm thu, phiên bản và phạm vi tiếp cận; giảm hỏi cần dữ liệu hành vi theo cùng định nghĩa, nhóm và thời gian. Giao đủ chức năng chưa chứng minh người dùng bớt vướng mắc.
3. **Đó là giả thuyết về cơ chế, không phải quan hệ chắc chắn.** Ví dụ, hướng dẫn chỉ giúp giảm lỗi nếu người gửi thấy và hiểu được. Khi giả định sai, đầu ra vẫn tồn tại nhưng kết quả có thể không đổi; nhóm cần điều tra và sửa cơ chế thay vì tăng thêm đầu ra một cách máy móc.
4. **Không.** Sớm/muộn là vị trí tương đối theo thời gian hoặc theo chuỗi; đầu ra/kết quả/tác động là vai trò logic. Giảm lỗi vừa là kết quả của hướng dẫn vừa có thể là tín hiệu sớm cho giảm công sức vận hành.
5. **Vì hồ sơ chậm có thể khác hồ sơ xử lý nhanh.** Loại chúng làm thay đổi nhóm phân tích và có thể giấu các ca khó. Phải báo phần chưa biết, chờ đủ cửa sổ hoặc nêu biên có thể xảy ra, không tự coi hồ sơ chờ là hồ sơ đúng.
6. **Năng lực và tiền mặt khác nhau.** Lương có thể vẫn trả như cũ; thời gian chỉ tạo lợi ích nếu thực sự giảm và dùng hữu ích. Còn phải trừ chi phí duy trì, công việc chuyển sang bên khác và xem đóng góp thực của sáng kiến.
7. **Hỏi ai đã biến mất khỏi mẫu số hồ sơ đã gửi và vì sao.** Kiểm tra phễu bắt đầu–gửi, nhóm bị chặn, tính hợp lệ của quy tắc và công sức phát sinh. Chưa đủ bằng chứng để kết luận chặn sai hay thành công chỉ từ hai tỷ lệ này.

</details>

## Checklist nghiệm thu

- [ ] Nêu rõ nhóm người dùng, can thiệp và ranh giới phân tích trước khi gắn nhãn các tầng.
- [ ] Phân biệt được nguồn lực, công việc và vật bàn giao; đầu ra có tiêu chí nghiệm thu kiểm chứng được.
- [ ] Chuỗi có đủ năm tầng, mỗi mũi tên ghi ít nhất một giả định có thể bị bằng chứng bác bỏ.
- [ ] Mục tiêu kết quả có đối tượng, chỉ số, mức nền, mức đích và thời hạn quan sát.
- [ ] Tử số, mẫu số, khử trùng, phạm vi, loại trừ và cửa sổ theo dõi được chốt trước khi đọc kết quả.
- [ ] Hồ sơ chưa có quyết định và lượt tạo chưa hết cửa sổ được báo riêng, không âm thầm loại hoặc coi là thành công.
- [ ] Báo chênh lệch điểm phần trăm tách khỏi thay đổi tương đối; so sánh lợi ích ở cùng khối lượng nếu dùng ước tính chuẩn hóa.
- [ ] Có chỉ số bảo vệ cả người bỏ dở, thời gian tác vụ và trường hợp hợp lệ bị chặn; ngưỡng cùng hành động khi vi phạm được chốt trước.
- [ ] Ngoại lệ nghiệp vụ có đường xử lý và được giữ trong báo cáo phạm vi, không ép người dùng nhập sai để đi tiếp.
- [ ] Báo cáo tách điều quan sát được khỏi giả thuyết nhân quả; ghi thay đổi đồng thời, giới hạn so sánh và bằng chứng còn thiếu.
- [ ] Không gọi thời gian chờ giảm hoặc năng lực giải phóng là tiền tiết kiệm nếu chưa xác nhận lao động, chi phí và lợi ích ròng.
- [ ] Phiếu quyết định ghi rõ tiếp tục, điều chỉnh hay dừng; có người phụ trách và điều kiện đánh giá lại, không mở rộng khi chưa đọc được bảo vệ.

## Kết luận

Đầu vào cho biết nguồn lực; hoạt động cho biết công việc; đầu ra cho biết thứ đã bàn giao; kết quả cho biết điều đã thay đổi; tác động cho biết ý nghĩa rộng hơn của thay đổi đó. Quản lý sản phẩm cần nối các tầng bằng giả thuyết có thể kiểm chứng, chứ không chỉ xếp chúng cạnh nhau.

Khi trình bày một sáng kiến, hãy tách rõ **đã làm**, **đã giao**, **đã quan sát** và **đang kỳ vọng**. Cách diễn đạt này giúp nhóm ưu tiên theo giá trị, tổ chức ra mắt có đo lường và đổi hướng khi bằng chứng cho thấy giải pháp chưa giải quyết được vấn đề của người dùng.

## Tài liệu tham khảo

Các liên kết dưới đây dẫn tới trang gốc chính thức; tìm theo đúng tên tài liệu nêu kèm để tránh nhầm nguồn diễn giải thứ cấp.

1. [W.K. Kellogg Foundation — Logic Model Development Guide](https://www.wkkf.org/)
   - Tra cứu cách nối inputs, activities, outputs, outcomes và các giả định trong mô hình logic; dùng để rà soát chuỗi và điều kiện nối tầng của sáng kiến.
2. [OECD — Glossary of Key Terms in Evaluation and Results-Based Management](https://www.oecd.org/)
   - Tra cứu các thuật ngữ input, activity, output, outcome, impact và attribution; đối chiếu cách dùng trong đánh giá thay vì đồng nhất mọi con số với thành tích.
3. [CDC — Program Evaluation Framework](https://www.cdc.gov/)
   - Tra cứu mô tả chương trình bằng logic model, thu thập bằng chứng và xây dựng kết luận đánh giá; dùng để kiểm tra quan hệ giữa hoạt động, kết quả và quyết định tiếp theo.
