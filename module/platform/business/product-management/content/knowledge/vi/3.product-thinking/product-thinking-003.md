# Tư duy hệ thống và tác động dây chuyền của quyết định sản phẩm

> **Trọng tâm bài học:** theo dấu một quyết định sản phẩm từ lợi ích trước mắt đến hàng chờ, chi phí, hành vi và chất lượng của các bên dùng chung nguồn lực. **Nguyên tắc cốt lõi:** chỉ số của một bộ phận tốt lên chưa chứng minh toàn hệ thống tốt lên; cần kiểm chứng cơ chế, theo dõi độ trễ và đặt điều kiện bảo vệ trước khi mở rộng.

## Mục tiêu học tập

- Xác định ranh giới, các bên liên quan và điểm bàn giao của một quyết định sản phẩm.
- Phân biệt lượng tích lũy với dòng thay đổi, vòng khuếch đại với vòng cân bằng.
- Tính hàng chờ và các tỷ lệ kết quả với mẫu số, đơn vị, cửa sổ quan sát rõ ràng.
- Phân tích tác động dây chuyền, độ trễ và ảnh hưởng chéo giữa các nhóm dùng chung nguồn lực.
- Thiết kế bản ghi quyết định có giới hạn thử, chỉ số bảo vệ, người chịu trách nhiệm và nhánh xử lý ngoại lệ.

Một quyết định sản phẩm hiếm khi chỉ thay đổi một màn hình hay một chỉ số. Thêm chương trình giảm giá có thể làm đơn hàng tăng, nhưng đồng thời làm quá tải khâu thực hiện, kéo dài thời gian chờ, tăng số lần hủy và khiến người dùng không quay lại. Rút ngắn biểu mẫu có thể tăng tỷ lệ đăng ký, nhưng cũng có thể làm đội bán hàng mất thông tin cần thiết để phục vụ đúng khách hàng.

Trong quản lý sản phẩm, **tư duy hệ thống** là cách xem quyết định trong mạng lưới các thành phần, quan hệ và phản hồi tạo ra kết quả theo thời gian. Mục đích không phải vẽ một sơ đồ thật lớn. Mục đích là nhận ra điều gì có thể thay đổi ngoài tác động trực tiếp, kiểm chứng các giả định quan trọng và chọn cách triển khai tạo giá trị bền vững.

## 1. Từ tính năng riêng lẻ đến hệ thống tạo giá trị

### 1.1. Sản phẩm không chỉ là phần mềm

Người dùng trải nghiệm kết quả của cả hệ thống, không chỉ phần mà một đội trực tiếp sở hữu. Với ứng dụng đặt bữa trưa, hệ thống có thể gồm:

- Người đặt món: nhu cầu, thời gian nghỉ trưa, khả năng chi trả, mức độ tin tưởng.
- Ứng dụng: tìm món, thông tin thời gian giao, thanh toán, theo dõi và hỗ trợ.
- Quán ăn: tồn nguyên liệu, năng lực chế biến, khả năng xác nhận đơn.
- Người giao hàng: độ phủ, số đơn đang nhận, thời gian di chuyển.
- Vận hành: xử lý ngoại lệ, hoàn tiền, giải quyết khiếu nại.
- Doanh nghiệp: định vị, mô hình doanh thu, ngân sách khuyến mại và chất lượng dịch vụ.
- Môi trường bên ngoài: thời tiết, giao thông, đối thủ, lịch nghỉ và quy định liên quan.

Một nút “Đặt lại món cũ” có thể giúp khách thao tác nhanh hơn. Nhưng nếu món đã hết, thông tin tồn kho cập nhật chậm và quy trình thay món không tốt, hệ thống chỉ chuyển công sức từ lúc đặt món sang lúc giải quyết sự cố.

**Đơn vị phân tích thích hợp là kết quả người dùng cần đạt**, chẳng hạn “nhận được bữa trưa đúng thời gian và đúng kỳ vọng”, thay vì chỉ “hoàn tất thanh toán”.

### 1.2. Tối ưu cục bộ và tối ưu toàn hệ thống

Tối ưu cục bộ là cải thiện một phần hoặc chỉ số mà chưa xét đầy đủ kết quả chung. Điều đó không mặc nhiên sai. Rủi ro xuất hiện khi chỉ số của một phần bị coi là mục tiêu cuối cùng.

| Quyết định | Lợi ích nhìn thấy ngay | Tác động dây chuyền cần kiểm tra |
|---|---|---|
| Giảm số bước đăng ký | Nhiều người hoàn tất hơn | Người dùng có hiểu giá trị và dùng được sản phẩm không? |
| Thưởng đội bán hàng theo số hợp đồng | Tăng hợp đồng mới | Có bán cho nhóm không phù hợp, dẫn đến triển khai khó và rời bỏ sớm không? |
| Tăng thông báo nhắc quay lại | Tăng lượt mở ứng dụng | Có làm tăng tắt thông báo, gỡ ứng dụng hoặc mất niềm tin không? |
| Giảm thời gian xử lý mỗi yêu cầu hỗ trợ | Xử lý được nhiều lượt hơn | Người dùng có phải liên hệ lại vì vấn đề chưa được giải quyết không? |
| Giảm giá ở giờ cao điểm | Tăng số đơn được tạo | Năng lực phục vụ có đáp ứng được, biên đóng góp có còn chấp nhận được không? |

Câu hỏi kiểm tra hữu ích: **“Chỉ số này tốt lên nhờ tạo thêm giá trị, hay nhờ chuyển chi phí sang người dùng, đội khác hoặc tương lai?”**

## 2. Chọn ranh giới trước khi phân tích

Không thể mô hình hóa mọi thứ. Ranh giới quá hẹp làm bỏ sót tác động; ranh giới quá rộng khiến phân tích không dẫn tới quyết định.

Có thể tra cứu cách xác định phạm vi và lập bản đồ hệ thống trong [Systems Thinking Toolkit của Government Office for Science](https://www.gov.uk/government/publications/systems-thinking-for-civil-servants/toolkit).

Hãy viết rõ bốn yếu tố:

1. **Quyết định:** đang cân nhắc thay đổi điều gì, ở đâu và cho ai?
2. **Kết quả:** người dùng và doanh nghiệp cần điều gì tốt lên?
3. **Phạm vi:** thành phần nào nằm trong phân tích, thành phần nào chỉ là điều kiện bên ngoài?
4. **Chân trời thời gian:** cần nhìn kết quả tức thời, sau vài chu kỳ sử dụng hay trong dài hạn?

Ví dụ giả định xuyên suốt bài:

> BữaTrưa là dịch vụ đặt và giao bữa trưa. Đội sản phẩm cân nhắc trợ giá giao hàng để tăng sử dụng tại một khu vực. Quyết định đang xét là thử chương trình trong giờ cao điểm, không phải mở toàn bộ thành phố. Kết quả mong muốn là tăng số bữa trưa được phục vụ thành công và khả năng quay lại, với chất lượng phục vụ cùng mức chi phí chấp nhận được.

Phạm vi tối thiểu của quyết định này cần có khách hàng, quán, người giao hàng, năng lực hỗ trợ và chi phí trợ giá. Không nhất thiết mô hình hóa chi tiết mọi tuyến đường. Tuy nhiên, phải ghi nhận giao thông là yếu tố có thể làm thay đổi năng lực giao.

### 2.1. Theo dấu điểm bàn giao

Những nơi dễ có tác động dây chuyền là điểm công việc chuyển từ bên này sang bên khác:

```text
Khách tạo đơn → Quán xác nhận → Quán chuẩn bị → Nhận giao → Giao thành công
                       ↘ Hết món / chờ lâu / sai món → Hỗ trợ → Hoàn tiền hoặc khắc phục
```

Với mỗi điểm bàn giao, hỏi: đầu vào là gì, ai tiếp nhận, có đủ năng lực không, trạng thái có được chia sẻ không và ai chịu trách nhiệm khi thất bại? Sản phẩm có thể giảm thời gian ở bước đầu nhưng làm tăng hàng chờ ở bước sau.

### 2.2. Đừng chỉ nhìn người dùng trung bình

Một thay đổi có thể có lợi cho số đông nhưng gây thiệt hại đáng kể cho một nhóm nhỏ. Với BữaTrưa, cần tách khách mới và khách cũ, khu vực gần và xa, quán lớn và nhỏ, đơn được trợ giá và đơn không được trợ giá.

Người không nhận khuyến mại vẫn có thể bị ảnh hưởng nếu họ dùng chung quán hoặc nguồn lực giao hàng. Đó là lý do ranh giới phân tích thường rộng hơn danh sách người nhìn thấy tính năng.

## 3. Những khái niệm cốt lõi

### 3.1. Thành phần, quan hệ và mục tiêu

Một danh sách các bộ phận chưa phải mô hình hệ thống. Điều quan trọng là **quan hệ** giữa chúng: nhiều đơn hơn tác động thế nào đến hàng chờ; hàng chờ ảnh hưởng ra sao đến chất lượng; chất lượng làm thay đổi hành vi sử dụng trong tương lai như thế nào.

Mục tiêu và quy tắc vận hành cũng định hình hành vi. Nếu đội chỉ được đánh giá bằng đơn được tạo, họ có thể đẩy mạnh tăng đơn ngay cả khi số đơn hoàn tất đúng giờ không tăng tương ứng.

### 3.2. Lượng tích lũy và dòng thay đổi

**Lượng tích lũy** là trạng thái có thể tăng hoặc giảm theo thời gian, ví dụ số đơn đang chờ, số yêu cầu hỗ trợ chưa xử lý hay số người dùng còn hoạt động. **Dòng thay đổi** làm tăng hoặc giảm lượng đó, ví dụ đơn mới đến và đơn được hoàn thành.

```text
Số đơn chờ cuối kỳ
= Số đơn chờ đầu kỳ
+ Số đơn mới vào hàng chờ trong kỳ
- Số đơn rời hàng chờ trong kỳ
```

Cần định nghĩa “rời hàng chờ”: hoàn thành một công đoạn, hủy hay chuyển sang trạng thái khác. Không được coi đơn bị hủy là đơn đã phục vụ thành công chỉ vì hàng chờ giảm.

Ví dụ giả định, xét riêng hàng chờ chuẩn bị món:

- Đầu giờ có 10 đơn chưa được xử lý.
- Mỗi giờ có 150 đơn mới vào hàng chờ.
- Quán xử lý được 120 đơn mỗi giờ.
- Trong hai giờ phân tích, tạm giả định không có hủy đơn, không bổ sung năng lực và tốc độ trên giữ nguyên.

Sau giờ thứ nhất, số đơn chờ là `10 + 150 - 120 = 40`. Sau giờ thứ hai, số đơn chờ là `40 + 150 - 120 = 70`.

Tốc độ tạo đơn tăng không có nghĩa năng lực phục vụ tăng. Nếu đầu vào vượt đầu ra đủ lâu, phần chênh lệch tích lũy thành hàng chờ. Không nên lấy số đơn chờ này chia đơn giản thành một cam kết thời gian giao, vì còn thời gian chế biến, di chuyển, thứ tự xử lý và biến động thực tế.

### 3.3. Nút thắt và phụ thuộc

Nút thắt là khâu giới hạn thông lượng trong phạm vi và thời điểm đang xét. BữaTrưa có thể có đủ người giao nhưng thiếu năng lực chế biến. Tăng ngân sách thu hút khách khi đó không giải quyết vấn đề hoàn tất đơn.

Nút thắt có thể dịch chuyển. Sau khi tăng năng lực quán, khâu nhận giao có thể trở thành giới hạn mới. Vì vậy, “đã giải quyết nút thắt” không đồng nghĩa toàn hệ thống có năng lực vô hạn.

### 3.4. Độ trễ

Nguyên nhân và kết quả không phải lúc nào cũng xuất hiện cùng lúc:

- Trợ giá có thể làm số đơn tăng ngay trong ngày.
- Đơn chậm làm tăng yêu cầu hỗ trợ sau khi thời gian chờ vượt kỳ vọng.
- Một trải nghiệm tệ có thể chỉ thể hiện thành giảm quay lại ở tuần sau.
- Tuyển thêm nhân sự có thể chưa tạo năng lực ngay vì cần hướng dẫn và làm quen.

Nếu đánh giá chương trình chỉ trong ngày đầu, đội có thể thấy lợi ích nhưng chưa nhìn thấy hết chi phí. Nếu liên tục thay đổi chính sách trước khi tác động cũ bộc lộ, đội cũng khó xác định điều gì đang gây ra kết quả.

### 3.5. Ngưỡng và quan hệ phi tuyến

Không phải cứ tăng đầu vào một lượng thì đầu ra thay đổi tương ứng. Khi hệ thống còn dư năng lực, thêm một ít đơn có thể không gây vấn đề. Khi đã gần giới hạn, cùng một lượng tăng thêm có thể làm hàng chờ và biến động thời gian phục vụ tăng mạnh.

Vì vậy, kết quả của thử nghiệm quy mô nhỏ vào giờ vắng không đủ để khẳng định chương trình sẽ hoạt động giống vậy ở giờ cao điểm hoặc khi mở rộng gấp nhiều lần.

## 4. Vòng phản hồi: vì sao hệ thống tự khuếch đại hoặc tự kìm hãm

Vòng phản hồi xuất hiện khi kết quả của một thay đổi quay lại ảnh hưởng đến chính biến ban đầu.

Khái niệm vòng phản hồi cùng lượng tích lũy và dòng thay đổi được trình bày trong [Introduction to System Dynamics của MIT OpenCourseWare](https://www.ocw.mit.edu/courses/15-871-introduction-to-system-dynamics-fall-2013/).

### 4.1. Vòng khuếch đại

Ví dụ một vòng tăng trưởng thuận lợi:

```text
Nhiều đơn hoàn tất đúng kỳ vọng
→ Khách tin tưởng hơn
→ Tăng khả năng quay lại và giới thiệu
→ Nhiều đơn hơn
→ Có thêm cơ hội hoàn tất đơn đúng kỳ vọng
```

Vòng này chỉ hoạt động thuận lợi khi năng lực thực hiện theo kịp. Cùng cấu trúc khuếch đại cũng có thể đi theo hướng xấu: trải nghiệm tệ làm giảm quay lại; quy mô giảm làm nguồn lực đầu tư chất lượng bị thu hẹp; chất lượng tiếp tục giảm. Không được mặc định mối liên hệ đó tồn tại nếu chưa có bằng chứng về cách phân bổ nguồn lực.

**“Khuếch đại” mô tả động lực, không có nghĩa “tốt”.**

### 4.2. Vòng cân bằng

Một vòng cân bằng có thể hạn chế tăng trưởng:

```text
Số đơn đến tăng
→ Tải công việc tăng
→ Thời gian chờ tăng
→ Khả năng khách chấp nhận đặt đơn giảm
→ Số đơn đến bị kìm lại
```

Đây không phải cơ chế điều tiết nên dựa vào: hệ thống có thể tự giảm tải bằng cách làm người dùng thất vọng. Đội sản phẩm cần tìm cách cân bằng tốt hơn, chẳng hạn giới hạn số suất ưu đãi theo năng lực hoặc hiển thị thời gian dự kiến trung thực.

### 4.3. Đọc dấu của quan hệ nhân quả

Trong sơ đồ nhân quả:

- Dấu `+`: khi một biến tăng, biến sau có xu hướng tăng, nếu các điều kiện khác giữ nguyên; khi biến đầu giảm, biến sau có xu hướng giảm.
- Dấu `−`: khi một biến tăng, biến sau có xu hướng giảm, và ngược lại.
- Ghi chú độ trễ: kết quả không xuất hiện ngay.

Dấu này không mang nghĩa tốt hoặc xấu. “Thời gian chờ tăng → khiếu nại tăng” là quan hệ `+`, nhưng không phải điều tốt.

```mermaid
flowchart LR
    A[Đơn mới mỗi giờ] -->|+| B[Số đơn đang chờ]
    B -->|+| C[Thời gian chờ]
    C -->|−| D[Khả năng khách tiếp tục đặt]
    D -->|+| A
    C -->|+ có độ trễ| E[Yêu cầu hỗ trợ]
    F[Năng lực xử lý đơn] -->|−| B
```

Sơ đồ trên là mô hình giả thuyết, không phải bằng chứng rằng mọi mũi tên luôn đúng. Quan hệ giữa số đơn mới và hàng chờ phụ thuộc vào năng lực xử lý. Sơ đồ không thay thế phép cân bằng dòng vào, dòng ra.

Một cách kiểm tra vòng: đếm số quan hệ ngược chiều. Nếu số đó lẻ, vòng có tính cân bằng; nếu chẵn, vòng có tính khuếch đại. Cách đọc này chỉ mô tả chiều phản hồi trong mô hình, không cho biết độ mạnh, tốc độ hoặc kết quả cuối cùng.

## 5. Phân tích tác động bậc một, bậc hai và dài hạn

Không cần cố dự đoán vô hạn. Hãy đi theo những chuỗi có cơ chế hợp lý và có thể ảnh hưởng đáng kể đến quyết định.

| Lớp tác động | Câu hỏi | Ví dụ với trợ giá giờ trưa |
|---|---|---|
| Trực tiếp | Điều gì thay đổi ngay khi triển khai? | Giá khách trả thấp hơn, số đơn đến có thể tăng |
| Dây chuyền | Ai hoặc khâu nào phải phản ứng? | Quán, giao hàng, hỗ trợ nhận thêm việc |
| Phản hồi | Phản ứng đó quay lại ảnh hưởng hành vi thế nào? | Chờ lâu có thể làm tăng hủy và giảm lần đặt sau |
| Tích lũy | Điều gì dồn lại qua nhiều chu kỳ? | Yêu cầu chưa xử lý, chi phí trợ giá, niềm tin suy giảm |
| Thích nghi | Các bên có đổi cách hành động không? | Khách chờ ưu đãi; quán thay đổi giờ mở hoặc mức tham gia |

### 5.1. Tác động ngoài ý muốn và dịch chuyển gánh nặng

Một giải pháp có thể giảm triệu chứng trước mắt nhưng làm chậm việc xử lý nguyên nhân. Nếu mỗi lần giao trễ đều được bù bằng mã giảm giá mà không cải thiện khả năng phục vụ, đội có thể duy trì số lượt quay lại ngắn hạn nhưng tăng chi phí, tạo thêm nhu cầu vào khâu đang quá tải và tiếp tục phát sinh giao trễ.

Không phải mã bù luôn sai. Nó có thể cần thiết để khắc phục trải nghiệm hiện tại. Vấn đề là phải phân biệt:

- **Khắc phục hậu quả:** hoàn tiền, xin lỗi, hỗ trợ khách đang gặp sự cố.
- **Giảm nguyên nhân:** giới hạn tải phù hợp, làm rõ tồn kho, sửa quy trình bàn giao hoặc tăng năng lực thực tế.

Cần theo dõi cả hai, thay vì dùng biện pháp khắc phục làm bằng chứng rằng nguyên nhân đã được giải quyết.

### 5.2. Động cơ khuyến khích làm thay đổi hệ thống

Khi một chỉ số trở thành mục tiêu thưởng phạt, con người có thể điều chỉnh hành vi để tối ưu nó. Ví dụ:

- Thưởng theo đơn đã xác nhận có thể khiến quán nhận nhiều hơn khả năng thực hiện.
- Đánh giá hỗ trợ theo thời gian đóng yêu cầu có thể khuyến khích đóng sớm dù khách chưa được giải quyết.
- Đánh giá tăng trưởng chỉ bằng khách mới có thể làm giảm chú ý đến khách cũ và chất lượng giữ chân.

Đừng kết luận ngay rằng nhân sự thiếu trách nhiệm. Trước hết cần xem mục tiêu, quy tắc ghi nhận, thông tin họ có và giới hạn họ phải đối mặt. Thiết kế chỉ số nên phản ánh giá trị thực hiện được, kèm kiểm tra chất lượng và tác động lên các nhóm khác.

## 6. Ví dụ định lượng: nhiều đơn hơn có thể tạo ít giá trị hơn

Các số sau là dữ liệu giả định để luyện tư duy, không phải chuẩn ngành. Xét hai ngày có quy mô thị trường tương đương; đây mới là so sánh mô tả, chưa chứng minh chương trình gây ra mọi khác biệt.

| Chỉ tiêu | Ngày thông thường | Ngày trợ giá |
|---|---:|---:|
| Đơn được tạo | 600 | 900 |
| Tỷ lệ hủy trên đơn được tạo | 5% | 15% |
| Đơn hoàn tất | 570 | 765 |
| Biên đóng góp bình quân mỗi đơn hoàn tất | 20.000 đồng | 8.000 đồng |

Trong ví dụ này, biên đóng góp mỗi đơn hoàn tất là doanh thu doanh nghiệp giữ lại trừ các chi phí biến đổi được quy định trong bài, **đã bao gồm trợ giá và chi phí phục vụ biến đổi của đơn hoàn tất**. Chưa tính chi phí đơn bị hủy, chi phí cố định và các ảnh hưởng giữ chân về sau. Do đó, tổng bên dưới không phải lợi nhuận toàn doanh nghiệp.

```text
Ngày thông thường:
600 × (1 − 5%) = 570 đơn hoàn tất
570 × 20.000 = 11.400.000 đồng biên đóng góp

Ngày trợ giá:
900 × (1 − 15%) = 765 đơn hoàn tất
765 × 8.000 = 6.120.000 đồng biên đóng góp
```

Số đơn được tạo tăng 50%. Số đơn hoàn tất tăng khoảng 34,2%. Nhưng tổng biên đóng góp trong phạm vi tính giảm khoảng 46,3%.

Điều này không tự động kết luận rằng phải dừng mọi trợ giá. Doanh nghiệp có thể chấp nhận đầu tư để thu hút nhóm khách phù hợp. Tuy nhiên, để biện minh cho khoản đầu tư, cần bằng chứng về giá trị tương lai, ngân sách chịu được và chất lượng không bị tổn hại vượt giới hạn. Không được xem số đơn tăng là đủ để tuyên bố thành công.

Các câu hỏi tiếp theo:

1. Đơn tăng là nhu cầu mới hay khách chuyển đơn từ ngày khác, khung giờ khác hoặc từ nhóm không được trợ giá?
2. Đơn hoàn tất có đúng thời gian, đúng món và giải quyết được nhu cầu của khách không?
3. Khách mới có quay lại khi không còn ưu đãi không?
4. Chi phí hủy, hỗ trợ và khắc phục trải nghiệm là bao nhiêu?
5. Chương trình có làm chất lượng đơn không được trợ giá giảm không?
6. Có nhóm quán hoặc khu vực nào chịu tác động lớn hơn số trung bình không?

## 7. Từ sơ đồ hệ thống đến lựa chọn sản phẩm

### Bước 1: Viết quyết định và giả thuyết có thể kiểm tra

Tránh giả thuyết mơ hồ như “trợ giá giúp tăng trưởng”. Một giả thuyết hữu ích hơn:

> Trợ giá có giới hạn cho nhóm khách mới tại khu vực còn dư năng lực sẽ tăng số bữa trưa được giao thành công và tạo thêm khách quay lại, trong khi chất lượng phục vụ và chi phí nằm trong giới hạn đã thống nhất.

Giả thuyết này chứa nhóm áp dụng, cơ chế dự kiến và điều kiện để không đánh đổi quá mức.

### Bước 2: Xác định đường đi của giá trị và của rủi ro

Vẽ từ quyết định đến kết quả cuối cùng, không dừng ở một chỉ số trung gian:

```text
Ưu đãi → Dễ thử hơn → Đơn phù hợp được tạo → Phục vụ thành công
        → Khách nhận được giá trị → Quay lại khi có nhu cầu

Ưu đãi → Tải tăng → Quá năng lực → Chờ lâu / hủy
        → Chi phí khắc phục + giảm tin tưởng → Giảm giá trị tương lai
```

### Bước 3: Xếp hạng giả định theo mức ảnh hưởng và độ chắc chắn

| Giả định | Điều gì xảy ra nếu sai? | Cách tìm bằng chứng |
|---|---|---|
| Khu vực còn dư năng lực vào giờ thử | Tăng đơn gây quá tải | Đo tải theo khung giờ, xem hàng chờ, trao đổi với vận hành |
| Khách ưu đãi có nhu cầu dùng lặp lại | Chỉ mua khi được trợ giá | Theo dõi nhóm khách theo thời điểm bắt đầu, sau khi ưu đãi kết thúc |
| Khách hiện tại không bị ảnh hưởng đáng kể | Tăng trưởng mới làm mất khách cũ | So sánh chất lượng theo nhóm và nguồn lực dùng chung |
| Biên đóng góp được tính đầy đủ | Đánh giá thấp chi phí mở rộng | Thống nhất định nghĩa chi phí với tài chính và vận hành |

Ưu tiên kiểm chứng giả định vừa quan trọng vừa ít chắc chắn. Không cần thu thập mọi dữ liệu trước khi làm một thử nghiệm nhỏ có kiểm soát.

### Bước 4: So sánh các phương án thay vì chỉ chọn “bật” hoặc “tắt”

| Phương án | Lợi thế | Rủi ro và điều kiện |
|---|---|---|
| Trợ giá đại trà giờ cao điểm | Tạo nhu cầu nhanh | Dễ tác động vào lúc hệ thống ít dư năng lực nhất |
| Trợ giá khung giờ thấp tải | Có thể sử dụng năng lực còn trống | Chưa chắc phù hợp thời điểm người dùng thực sự cần |
| Giới hạn suất theo khu vực và khung giờ | Kiểm soát tải và chi phí | Cần thông báo rõ điều kiện, tránh tạo kỳ vọng sai |
| Sửa khả năng phục vụ trước rồi mới tăng cầu | Bảo vệ chất lượng khi mở rộng | Chậm có kết quả tăng trưởng trước mắt; phải xác nhận đúng nút thắt |
| Cải thiện chọn món và thông tin thời gian giao | Giảm bất định cho khách | Không thay thế việc bổ sung năng lực nếu thiếu năng lực thật |

Chọn phương án dựa trên nút thắt, chiến lược và bằng chứng, không dựa riêng vào phương án dễ làm nhất.

### Bước 5: Giao trách nhiệm xuyên suốt

Quyết định ảnh hưởng nhiều bộ phận cần có người theo dõi kết quả chung, không chỉ người hoàn tất tính năng. Trước khi thử, thống nhất ai theo dõi tải, ai điều chỉnh giới hạn ưu đãi, ai xử lý khách bị ảnh hưởng và ai quyết định tạm dừng.

Điểm bàn giao phải có tín hiệu rõ. “Vận hành sẽ tự xử lý khi quá tải” không phải một kế hoạch nếu chưa có ngưỡng, quyền hành động và phương án cụ thể.

## 8. Đo lường theo hệ thống

### 8.1. Tách kết quả, tín hiệu sớm và chỉ số bảo vệ

| Nhóm đo lường | Vai trò | Ví dụ |
|---|---|---|
| Kết quả người dùng | Xác nhận nhu cầu được giải quyết | Bữa trưa được giao đúng cam kết, mức hài lòng sau trải nghiệm |
| Kết quả doanh nghiệp | Xác nhận tính bền vững | Biên đóng góp, khách quay lại không cần ưu đãi |
| Tín hiệu sớm | Phát hiện vấn đề trước khi hậu quả đầy đủ xuất hiện | Tải theo khung giờ, số đơn chờ, thời gian xác nhận |
| Chỉ số bảo vệ | Đặt giới hạn không được đánh đổi quá mức | Hủy, hoàn tiền, khiếu nại, chất lượng khách cũ, quá tải nhân sự |

Số đơn được tạo là tín hiệu hữu ích nhưng không đại diện đầy đủ cho giá trị. Một chỉ số kết quả tốt cũng không đủ nếu không biết chi phí và thiệt hại đi kèm.

### 8.2. Định nghĩa mẫu số và cửa sổ thời gian

“90% giao đúng giờ” chưa rõ nghĩa nếu thiếu định nghĩa. Cần biết:

- Đúng giờ so với cam kết nào, cam kết được ghi tại thời điểm nào?
- Mẫu số là đơn được tạo, đơn được chấp nhận hay chỉ đơn hoàn tất?
- Đơn hủy được xử lý ra sao?
- Đo theo giờ cao điểm, theo ngày hay theo tuần?
- Nhóm nào có dữ liệu thiếu hoặc chưa đủ thời gian quan sát?

Nếu chỉ đo đúng giờ trong các đơn đã hoàn tất, tỷ lệ có thể đẹp lên khi đơn khó đều bị hủy. Vì vậy, nên xem đồng thời số đơn hoàn tất đúng cam kết trên toàn bộ đơn được chấp nhận, tỷ lệ hủy và tỷ lệ đúng giờ trong đơn hoàn tất. Các chỉ số trả lời các câu hỏi khác nhau, không thay thế lẫn nhau.

### 8.3. Trung bình có thể che giấu thiệt hại

Thời gian giao trung bình ổn định không đảm bảo mọi nhóm đều ổn. Cần xem phân bố thời gian chờ, phần đuôi chậm, khu vực và quán có tải cao. Với nhóm khách bắt đầu sử dụng trong chương trình, chỉ so sánh giữ chân khi họ đã có cùng độ dài thời gian để quay lại.

Đừng suy ra “không có tác động xấu” từ việc chỉ số chung chưa thay đổi trong một cửa sổ quá ngắn hoặc khi số quan sát còn ít.

### 8.4. Thiết lập ngưỡng trước khi đọc kết quả

Ví dụ quy tắc vận hành cho một thử nghiệm học tập:

> Trong mỗi cửa sổ theo dõi đã thống nhất, nếu hủy vượt ngưỡng hoặc số đơn chờ tăng liên tục vượt khả năng xử lý, dừng cấp thêm ưu đãi trong khu vực đó; tiếp tục phục vụ các đơn đã nhận và xử lý khách bị ảnh hưởng. Chỉ mở lại khi đã xác nhận khả năng phục vụ và nguyên nhân được kiểm soát.

Giá trị ngưỡng cụ thể phải dựa trên đường cơ sở, mức cam kết với khách, biến động và khả năng ứng phó. Không có một con số chung phù hợp cho mọi sản phẩm. Quy tắc cần chỉ rõ nguồn dữ liệu, tần suất kiểm tra, người hành động và thời điểm đánh giá lại.

## 9. Kiểm chứng quan hệ nhân quả khi các bên dùng chung nguồn lực

Sơ đồ cho thấy một cơ chế có thể tồn tại. Dữ liệu cùng tăng hoặc cùng giảm chưa đủ chứng minh cơ chế đó đúng. Chẳng hạn, giao chậm và yêu cầu hỗ trợ có thể cùng tăng do mưa lớn, không chỉ do chương trình trợ giá.

### 9.1. Phân biệt ba mức phát biểu

1. **Quan sát:** trong ngày trợ giá, đơn tăng và hủy cũng tăng.
2. **Giả thuyết cơ chế:** trợ giá làm tăng tải, tải vượt năng lực, dẫn đến hủy.
3. **Kết luận có bằng chứng:** một thiết kế kiểm chứng phù hợp cùng dữ liệu cho phép ước lượng tác động của trợ giá, với các giới hạn đã nêu.

Không nhảy từ mức 1 sang mức 3 chỉ vì câu chuyện nghe hợp lý.

### 9.2. Thử nghiệm cá nhân có thể bị ảnh hưởng chéo

Nếu chia ngẫu nhiên từng khách thành nhóm nhận và không nhận ưu đãi nhưng cả hai dùng chung quán, chương trình có thể làm cả hai nhóm chờ lâu hơn. Nhóm không nhận ưu đãi lúc đó không còn đại diện hoàn toàn cho tình huống hệ thống không có chương trình.

Tùy bối cảnh, có thể cân nhắc thử theo cụm khu vực hoặc luân phiên khung thời gian. Nhưng các phương án này cũng có giới hạn:

- Khu vực khác nhau về nhu cầu và năng lực; cần thiết kế so sánh phù hợp.
- Người giao hàng hoặc khách có thể di chuyển giữa các khu vực.
- Luân phiên thời gian chịu ảnh hưởng của thứ trong tuần, thời tiết và nhu cầu khác nhau.
- Hàng chờ, hành vi đã học hoặc ưu đãi còn hiệu lực có thể kéo ảnh hưởng sang kỳ kế tiếp.

Thiết kế cần phối hợp với người có chuyên môn phân tích thử nghiệm khi tác động và chi phí đáng kể. Nếu chỉ chạy một chương trình giới hạn để kiểm tra khả năng vận hành, hãy gọi đúng đó là thử nghiệm khả năng phục vụ, không tự coi là bằng chứng đầy đủ về hiệu quả tăng trưởng.

### 9.3. Kết hợp bằng chứng định lượng và định tính

Dữ liệu cho biết vấn đề xuất hiện ở đâu và mức độ nào. Quan sát quy trình cùng trao đổi với khách, quán và vận hành giúp hiểu cơ chế. Ví dụ, thời gian xác nhận tăng có thể do quán quá tải, do thông báo bị bỏ lỡ hoặc do thông tin món không cập nhật. Ba nguyên nhân đòi hỏi ba cách can thiệp khác nhau.

Định tính giúp giải thích và hình thành giả thuyết; không dùng vài cuộc trao đổi để thay cho đo quy mô tác động. Ngược lại, không dùng một biểu đồ tổng hợp để bỏ qua bằng chứng rõ ràng về điểm bàn giao bị hỏng.

## 10. Chọn điểm can thiệp và giữ khả năng đảo ngược

Một quyết định tốt không nhất thiết là quyết định có dự báo chính xác nhất. Nó có thể là quyết định tạo được bằng chứng với chi phí có giới hạn và còn khả năng điều chỉnh.

[Leverage Points của Donella Meadows](https://donellameadows.org/archives/leverage-points-places-to-intervene-in-a-system/) là nguồn gốc để tra cứu các kiểu can thiệp vào thông số, thông tin, quy tắc và mục tiêu. Danh sách dưới đây là cách áp dụng vào tình huống sản phẩm, không phải một thứ tự hiệu quả đã được kiểm chứng riêng cho BữaTrưa.

### 10.1. Can thiệp vào đâu?

- **Thông số:** đổi mức ưu đãi hoặc giới hạn số suất. Thường dễ thử, nhưng không chắc giải quyết nguyên nhân.
- **Thông tin:** làm rõ thời gian giao, tải hiện tại, món còn hay hết. Có thể giúp các bên phối hợp tốt hơn nếu thông tin chính xác và kịp thời.
- **Quy trình:** thay đổi cách nhận, chuyển và xử lý đơn để giảm lỗi bàn giao.
- **Năng lực:** bổ sung khả năng thực hiện ở đúng nút thắt, tính cả thời gian để năng lực mới thực sự hoạt động.
- **Quy tắc và mục tiêu:** chuyển từ thưởng theo đơn tạo sang giá trị được thực hiện cùng chất lượng phù hợp.

Không có thứ tự ưu tiên cố định cho mọi trường hợp. Hãy chọn theo nguyên nhân, chi phí, tốc độ tác động và tác dụng phụ. Can thiệp nhiều nơi đồng thời có thể cần thiết để bảo vệ dịch vụ, nhưng sẽ làm khó việc tách tác động của từng thay đổi.

### 10.2. Triển khai theo mức rủi ro

Một kế hoạch có thể gồm:

1. Kiểm tra dữ liệu và năng lực trong phạm vi nhỏ.
2. Thử với ngân sách, số suất, địa bàn và thời gian được giới hạn.
3. Theo dõi cả đơn ưu đãi và đơn dùng chung nguồn lực.
4. Giảm hoặc dừng cấp ưu đãi nếu chạm điều kiện bảo vệ.
5. Đợi đủ thời gian để đọc các kết quả có độ trễ trước khi mở rộng.
6. Mở rộng từng mức và kiểm tra lại nút thắt sau mỗi mức.

Tắt ưu đãi chỉ chặn thêm một nguồn nhu cầu mới. Nó không xóa các đơn đã nhận, chi phí đã phát sinh hay trải nghiệm đã hỏng. Vì vậy, khả năng đảo ngược phải bao gồm phương án thực hiện nghĩa vụ đang tồn tại, không chỉ một công tắc tắt tính năng.

## 11. Mẫu ghi quyết định theo tư duy hệ thống

Mẫu ngắn dưới đây giúp biến phân tích thành công việc có thể thực hiện. Đây không phải yêu cầu phải mô hình hóa mọi thứ.

```text
Quyết định:
Tăng hay không tăng ưu đãi tại khu vực và khung giờ nào?

Kết quả mong muốn:
Người dùng nhận thêm giá trị gì? Doanh nghiệp cần đạt điều gì?

Ranh giới và thời gian quan sát:
Ai nằm trong phạm vi? Ai có thể bị ảnh hưởng gián tiếp? Kết quả nào có độ trễ?

Cơ chế dự kiến:
Thay đổi → hành vi → thực hiện giá trị → kết quả.

Rủi ro dây chuyền:
Nút thắt, hàng chờ, chi phí dịch chuyển, nhóm chịu thiệt, vòng phản hồi.

Giả định quan trọng:
Điều gì chưa biết? Bằng chứng nào sẽ làm thay đổi quyết định?

Các phương án:
Không thay đổi, thay đổi nhỏ hơn, đổi thời điểm, sửa nút thắt trước.

Đo lường và điều kiện bảo vệ:
Định nghĩa chỉ số, mẫu số, phân nhóm, cửa sổ, ngưỡng và người theo dõi.

Triển khai và ứng phó:
Giới hạn thử, quyền tạm dừng, cách xử lý việc đã nhận, điều kiện mở lại.

Lần xem xét tiếp theo:
Khi nào có đủ bằng chứng? Ai cập nhật mô hình và quyết định?
```

Giá trị của bản ghi nằm ở việc làm rõ giả định và trách nhiệm. Đừng biến nó thành tài liệu chỉ để hợp thức hóa lựa chọn đã được chốt trước.

## Sản phẩm mẫu: bản quyết định thử trợ giá có kiểm soát

### Đầu vào và phạm vi

Đây là **tình huống giả định độc lập**, không cộng dữ liệu với ví dụ định lượng ở mục 6 hay Bài 4. Tại khu vực A của BữaTrưa, chín phiên giờ trưa tham chiếu ghi nhận trung bình 80 đơn được chấp nhận mỗi giờ, hủy 5% và hoàn tất đúng cam kết trên đơn được chấp nhận 90%. Các phiên này giúp đặt đường cơ sở, chưa phải nhóm đối chứng bảo đảm quan hệ nhân quả.

Vận hành xác nhận năng lực dự kiến của quán là 120 đơn/giờ, của khâu giao là 110 đơn/giờ trong điều kiện thời tiết bình thường. Không coi các mức bình quân này là bảo đảm xử lý mọi đợt dồn đơn. Khi bắt đầu phiên, hàng chờ chuẩn bị và tồn hỗ trợ đều bằng 0.

Nhóm cần quyết định có thử thêm tối đa 20 suất ưu đãi/giờ trong phiên 11:00–13:00 ngày D hay không. Mỗi suất cam kết tối đa 15.000 đồng trợ giá. PM và trưởng vận hành thống nhất các giới hạn dưới đây **cho ca học tập này**, không phải ngưỡng chuẩn áp dụng cho mọi dịch vụ.

### Đầu ra hoàn chỉnh: phiếu quyết định và bảng vận hành

**Quyết định:** thử tại A, không mở rộng khu vực; tối đa 5 suất trong mỗi khối 15 phút, không chuyển suất thừa sang khối sau, tối đa 40 suất và 600.000 đồng ngân sách cam kết cho cả phiên. Kỳ vọng sơ bộ là `80 + 20 = 100 đơn/giờ`, thấp hơn nút thắt dự kiến 110 đơn/giờ; đây chỉ là kiểm tra khả thi ban đầu, không phải dự báo chắc chắn nhu cầu hoặc thời gian giao.

**Giả thuyết:** giới hạn ưu đãi theo khả năng phục vụ có thể tạo thêm bữa trưa đúng cam kết mà không đẩy gánh nặng sang khách không ưu đãi và hỗ trợ. Phiên này kiểm tra khả năng vận hành, chưa đủ để kết luận tăng trưởng dài hạn.

| Thành phần phiếu | Quy định có thể thực hiện |
|---|---|
| Phạm vi ảnh hưởng | Theo dõi mọi đơn được chấp nhận tại A trong phiên, cả có và không có ưu đãi; theo dõi quán, giao hàng và hỗ trợ dùng chung |
| Nguồn dữ liệu | Nhật ký đơn có thời điểm chấp nhận, cam kết ban đầu, trạng thái cuối và nhãn ưu đãi; bảng hàng chờ chuẩn bị, tồn hỗ trợ, sổ cấp suất và ngân sách cam kết |
| Người theo dõi | Điều phối vận hành kiểm tra mỗi 5 phút; trưởng vận hành có quyền dừng cấp mới ngay, không phải đợi cuộc họp PM |
| Người quyết định | PM chốt giữ, sửa hay kết thúc thử sau khi nhận đánh giá vận hành và dữ liệu; chỉ PM cùng trưởng vận hành mới cho mở lại |
| Kết quả chất lượng | Với tập đơn được chấp nhận trong phiên, tính hủy/tổng được chấp nhận và đúng cam kết ban đầu/tổng được chấp nhận; xem riêng nhóm không ưu đãi |
| Mốc đọc kết quả | Rà soát lúc 14:00 ngày D; nếu đơn chưa có trạng thái cuối hoặc thiếu dữ liệu thì ghi chưa đủ bằng chứng, không công bố đạt chất lượng; xem lại quay lại ở D+7 với cửa sổ quan sát như nhau |

Các điều kiện trong bảng sau áp dụng theo **thứ tự ưu tiên từ trên xuống**. Hàng chờ là số đơn đã nhận đang chờ bắt đầu chuẩn bị; tồn hỗ trợ là số yêu cầu chưa giải quyết, không phải số yêu cầu mới đến trong 5 phút.

| Ưu tiên và điều kiện quan sát | Hành động | Trách nhiệm và điều kiện tiếp theo |
|---|---|---|
| 1. Dữ liệu vận hành cũ hơn 5 phút, thiếu nguồn bắt buộc, hoặc có sự cố làm giảm năng lực chưa đánh giá xong | Dừng cấp suất mới, ghi lý do; không coi ô trống là số 0 | Điều phối xác minh nguồn và năng lực; chỉ mở lại khi dữ liệu hiện hành và trưởng vận hành xác nhận an toàn |
| 2. Hàng chờ > 10 đơn hoặc tồn hỗ trợ > 8 yêu cầu ở bất kỳ lần kiểm tra nào | Dừng cấp mới, tập trung thực hiện các đơn đã nhận và xử lý khách bị ảnh hưởng | Trưởng vận hành điều phối khắc phục; cần hai lần kiểm tra liên tiếp cách nhau 5 phút ở mức hàng chờ ≤ 10 và tồn hỗ trợ ≤ 8, cùng xác nhận nguyên nhân đã kiểm soát, mới được xét mở lại |
| 3. Ngoài 11:00–13:00, đã cấp đủ 5 suất trong khối 15 phút, đủ 40 suất cả phiên, hoặc không còn đủ ngân sách cam kết cho một suất | Không cấp thêm; suất chưa dùng của khối trước không được dồn sang khối sau | Hệ thống ghi hạn mức và lý do; suất được cấp trước khi dừng vẫn được thực hiện theo cam kết, không tự thu hồi |
| 4. Không thuộc ba dòng trên | Cho phép cấp một suất và ghi tăng ngay số suất, ngân sách cam kết | Dành trước 15.000 đồng/suất; không cấp đồng thời vượt hạn mức do hai lượt kiểm tra cùng đọc một số cũ |

**Điều kiện kết thúc phiên:** đúng 13:00 dừng cấp mới và tiếp tục thực hiện nghĩa vụ đã nhận. Sau khi dữ liệu đã đầy đủ, chỉ đánh dấu đạt điều kiện chất lượng nếu hủy ≤ 5% và đúng cam kết ≥ 90% trên toàn bộ tập đơn, đồng thời nhóm không ưu đãi cũng đạt hai giới hạn này. Nếu nhóm quá nhỏ để kết luận ổn định, ghi bằng chứng chưa đủ và giữ phạm vi, không lấy một phiên đạt ngưỡng làm lý do mở rộng. Ngân sách phải không vượt 600.000 đồng. Việc đạt các điều kiện này chỉ cho phép cân nhắc bước thử kế tiếp, không thay cho kiểm chứng hiệu quả kinh tế và giữ chân.

**Nghiệm thu ba nhánh Given–When–Then:**

- **Nhánh bình thường:** Given 11:20 đã cấp 2 suất trong khối 11:15–11:30, dữ liệu mới, hàng chờ 6, hỗ trợ 3 và ngân sách còn đủ; When có yêu cầu hợp lệ; Then cấp 1 suất, cập nhật thành 3 suất trong khối và tăng cam kết 15.000 đồng.
- **Nhánh biên:** Given đã cấp 5 suất trong khối hiện tại dù hàng chờ bằng 0; When có yêu cầu thứ 6; Then không cấp thêm trong khối, không tự lấy hạn mức khối sau, thông báo rõ chương trình đã hết suất của khung hiện tại.
- **Nhánh ngoại lệ:** Given còn suất nhưng bảng hàng chờ đã cũ 6 phút; When điều phối kiểm tra; Then dừng cấp mới theo ưu tiên 1, xác minh nguồn, tiếp tục phục vụ đơn đã nhận. Không suy ra hệ thống còn rảnh từ số 0 cũ và không xóa cam kết cũ để làm đẹp số liệu.

### Vì sao chọn thiết kế này?

1. **Dùng nút thắt thay vì năng lực lớn nhất:** 110 đơn/giờ của giao hàng mới là giới hạn sơ bộ, không lấy 120 của quán làm năng lực chung. Hạn mức từng khối và hàng chờ bổ sung bảo vệ khi đầu vào dồn cục.
2. **Bảo vệ cả người không nhận ưu đãi:** cùng nguồn lực nghĩa là có ảnh hưởng chéo. Đọc chất lượng nhóm này ngăn kết quả bình quân che khuất việc ưu đãi lấy năng lực của khách hiện hữu.
3. **Tách điều khiển sớm với đánh giá kết quả trễ:** hàng chờ và tồn hỗ trợ giúp ứng phó trong phiên; hủy, đúng cam kết và quay lại cần đủ dữ liệu, không đọc người chưa có cơ hội quay lại như người đã rời bỏ.
4. **Dừng nhu cầu mới nhưng giữ nghĩa vụ cũ:** ngoại lệ dữ liệu và quá tải có quyền dừng rõ ràng; việc dừng không thu hồi ưu đãi đã cấp hay bỏ đơn đã nhận. Nhờ đó khả năng đảo ngược không chuyển thiệt hại sang khách.

## Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân hoặc hệ quả | Cách sửa cụ thể: Sai → Đúng |
|---|---|---|
| Chỉ nhìn một chỉ số tăng | Bỏ qua chất lượng, chi phí và khách mất đi | “Đơn tạo tăng nên mở rộng” → đọc thêm đơn đúng cam kết/đơn được chấp nhận, hủy, biên đóng góp và nhóm không ưu đãi |
| Vẽ quá nhiều mũi tên không có cơ chế | Không biết quan hệ nào quan trọng hoặc có bằng chứng | “Mọi bộ phận nối với nhau” → giữ quan hệ liên quan quyết định, ghi biến đầu, biến sau, chiều tác động và bằng chứng cần tìm |
| Coi sơ đồ là sự thật | Sơ đồ thường chứa giả định chưa kiểm chứng; dễ chọn sai chỗ can thiệp | “Ưu đãi chắc chắn gây hủy” → ghi đây là giả thuyết, đo tải và kiểm tra thời tiết, năng lực cùng các nguyên nhân thay thế |
| Giải thích mọi thứ sau khi đã xảy ra | Câu chuyện hợp lý không đảm bảo dự báo tốt; dễ chọn dữ liệu thuận ý | “Số nào xấu cũng do tăng trưởng” → ghi trước giả thuyết, tín hiệu dự kiến và bằng chứng khiến đội đổi quyết định |
| Bỏ qua độ trễ | Đọc lợi ích trước khi chi phí xuất hiện, đánh giá sai giữ chân | “Ngày đầu nhiều đơn là thành công” → tách kết quả trong phiên với quay lại sau chu kỳ; chỉ so sánh nhóm có cùng thời gian quan sát |
| Quy lỗi cho một đội | Hành vi có thể đến từ mục tiêu, thiếu thông tin và ràng buộc hệ thống | “Hỗ trợ đóng quá chậm” → đối chiếu dòng vào/ra, yêu cầu mở lại, năng lực và tiêu chí giải quyết thật; sửa quy tắc trước khi ép thời gian đóng |
| Mở rộng tuyến tính từ thử nghiệm nhỏ | Nút thắt và phản hồi đổi khi quy mô tăng, gây quá tải bất ngờ | “Gấp đôi suất sẽ gấp đôi đơn tốt” → tăng theo từng mức, kiểm tra lại năng lực nút thắt, hàng chờ và chỉ số bảo vệ ở mỗi mức |
| Phân tích mãi không quyết định | Mô hình không thể loại hết bất định; mất cơ hội học thực tế | “Cần vẽ xong toàn bộ hệ thống” → chọn một giả định rủi ro cao, một thử nhỏ có ngân sách, hạn mức, quyền dừng và ngày xem lại |

## Bài thực hành

Các bài độc lập, sắp từ tính toán cơ bản đến xử lý ngoại lệ và tổng hợp quyết định. Không cộng dữ liệu giữa các bài hoặc với Sản phẩm mẫu.

### Bài 1. Phân biệt lượng tồn và dòng xử lý

Một đội hỗ trợ bắt đầu ca với 14 yêu cầu chưa giải quyết. Trong mỗi giờ của hai giờ tiếp theo có 32 yêu cầu mới và giải quyết xong 26 yêu cầu. Giả định không mở lại, không gộp hay chuyển yêu cầu, các tốc độ giữ nguyên.

**Đầu ra:** xác định lượng tích lũy và hai dòng thay đổi kèm đơn vị; tính tồn cuối từng giờ; tính tốc độ giải quyết cần thiết trong giờ thứ ba để đưa tồn về 14 nếu vẫn có 32 yêu cầu mới. Nêu vì sao số đóng yêu cầu chưa tự chứng minh khách hài lòng.

### Bài 2. Phát hiện tối ưu cục bộ qua mẫu số

Một dịch vụ có hai phiên độc lập. Phiên A nhận 100 đơn, hoàn tất 95, trong đó đúng cam kết 90, hủy 5. Phiên B sau khi tăng quảng bá nhận 150 đơn, hoàn tất 120, trong đó đúng cam kết 96, hủy 30. Mọi đơn đều có trạng thái cuối, không còn đơn dở dang. Các phiên chưa được kiểm soát thời tiết, nguồn khách và năng lực phục vụ.

**Đầu ra:** tính đúng cam kết/đơn hoàn tất, đúng cam kết/đơn được chấp nhận và hủy/đơn được chấp nhận cho từng phiên. Viết kết luận tối đa ba câu về phát biểu “số đúng cam kết tăng nên toàn hệ thống tốt lên”, kèm một dữ kiện còn thiếu để kiểm tra cơ chế.

### Bài 3. Xử lý dữ liệu mất và nghĩa vụ đang tồn tại

Một nền tảng giao hoa thử khuyến mại; đây là ca khác BữaTrưa. Chính sách đã duyệt: dừng cấp mã nếu dữ liệu hàng chờ cũ **hơn 4 phút** hoặc hàng chờ **trên 12 đơn**; chỉ mở lại khi dữ liệu hiện hành, hàng chờ ≤ 12 ở hai lần kiểm tra cách nhau 5 phút và trưởng vận hành xác nhận. Đơn, mã đã nhận được giữ nguyên cam kết. Lúc 10:00, dashboard hiện 4 đơn chờ nhưng dấu thời gian là 09:53; còn 8 đơn đã nhận chưa giao, ngân sách vẫn còn. Lúc 10:05 có dữ liệu mới ghi 10 đơn chờ; lúc 10:10 dữ liệu hiện hành ghi 12 đơn chờ.

**Đầu ra:** viết bảng hành động tại ba thời điểm, nêu ai được mở lại, một tiêu chí Given–When–Then cho trường hợp dữ liệu trễ và cách xử lý 8 đơn đã nhận. Giải thích điều kiện đúng bằng 12 khác với lớn hơn 12 thế nào.

### Bài 4. Đánh giá chương trình dùng chung nguồn lực

Một khu vực của BữaTrưa thử ưu đãi cho khách mới. Xét hai cửa sổ giờ trưa, mỗi cửa sổ dài hai giờ. Các số là dữ liệu giả định; không có bằng chứng rằng hai cửa sổ tương đương về mọi yếu tố bên ngoài.

| Dữ kiện | Trước chương trình | Khi chạy chương trình |
|---|---:|---:|
| Đơn được chấp nhận | 200 | 300 |
| Đơn hoàn tất | 190 | 255 |
| Trong đó, hoàn tất đúng cam kết ban đầu | 180 | 210 |
| Đơn hủy | 10 | 45 |
| Yêu cầu hỗ trợ phát sinh trong cửa sổ | 12 | 36 |
| Yêu cầu hỗ trợ xử lý xong trong cửa sổ | 12 | 20 |

Đầu mỗi cửa sổ, có 8 yêu cầu hỗ trợ tồn. Giả định không mở lại, không gộp yêu cầu và không có nguồn vào hoặc ra khác. Đơn hủy và đơn hoàn tất bao phủ toàn bộ đơn được chấp nhận trong mỗi cửa sổ; không có đơn còn dở dang trong bảng.

Nhóm không nhận ưu đãi dùng chung quán và lực lượng giao hàng với nhóm nhận ưu đãi. Chưa có dữ liệu quay lại sau chương trình và chưa có số liệu biên đóng góp.

Hãy thực hiện:

1. Tính tỷ lệ hoàn tất, tỷ lệ hủy và tỷ lệ hoàn tất đúng cam kết trên đơn được chấp nhận ở mỗi cửa sổ.
2. Tính số yêu cầu hỗ trợ tồn cuối mỗi cửa sổ.
3. Vẽ một chuỗi tác động và một vòng phản hồi có thể giải thích rủi ro. Ghi rõ chỗ nào mới là giả thuyết.
4. Đánh giá phát biểu: “Đơn hoàn tất tăng, vì vậy chương trình thành công và có thể mở rộng ngay”.
5. Đề xuất một thay đổi có thể thử tiếp, các chỉ số cần bảo vệ và dữ liệu còn thiếu trước khi mở rộng.

<details>
<summary>Đáp án gợi ý cho Bài 1–4</summary>

### Đáp án Bài 1

- Lượng tích lũy là yêu cầu chưa giải quyết, đơn vị **yêu cầu**; dòng vào là 32 yêu cầu/giờ, dòng ra là 26 yêu cầu/giờ. Không so sánh trực tiếp số tồn với tốc độ nếu chưa quy về cùng khoảng thời gian.
- Tồn cuối giờ thứ nhất: `14 + 32 − 26 = 20`; cuối giờ thứ hai: `20 + 32 − 26 = 26`. Hàng tồn tăng 6 yêu cầu mỗi giờ vì dòng vào lớn hơn dòng ra.
- Giờ thứ ba cần giải quyết `26 + 32 − 14 = 44` yêu cầu để về mức 14. Đây là năng lực cần đạt trong giả định đề bài, không phải năng lực đã có của đội.
- Đóng yêu cầu có thể chỉ là đổi trạng thái. Cần kiểm tra vấn đề đã giải quyết và yêu cầu mở lại/liên hệ lại, vì đóng nhanh mà khách vẫn mắc lỗi chỉ chuyển công sức sang tương lai.

### Đáp án Bài 2

| Tỷ lệ | Phiên A | Phiên B |
|---|---:|---:|
| Đúng cam kết / đơn hoàn tất | 90/95 ≈ 94,7% | 96/120 = 80% |
| Đúng cam kết / đơn được chấp nhận | 90/100 = 90% | 96/150 = 64% |
| Hủy / đơn được chấp nhận | 5/100 = 5% | 30/150 = 20% |

Số đơn đúng cam kết tăng 6, nhưng tỷ lệ trên đơn được chấp nhận giảm 26 điểm phần trăm và hủy tăng 15 điểm phần trăm, nên chưa thể nói toàn hệ thống tốt lên. Chưa đủ bằng chứng quy mọi khác biệt cho quảng bá vì hai phiên còn khác các yếu tố chưa kiểm soát. Cần đo tải và hàng chờ theo công đoạn cùng năng lực thực tế để kiểm tra giả thuyết quá tải.

### Đáp án Bài 3

| Thời điểm | Hành động và lý do |
|---|---|
| 10:00 | Dừng cấp mã mới: dữ liệu cũ 7 phút, vượt 4 phút, dù con số hàng chờ hiển thị thấp và còn ngân sách; giao điều phối xác minh dữ liệu và theo dõi 8 đơn đã nhận |
| 10:05 | Giữ dừng, ghi lần kiểm tra hợp lệ thứ nhất với 10 đơn; một lần chưa đủ điều kiện mở lại |
| 10:10 | Ghi lần hợp lệ thứ hai với 12 đơn, cách lần trước 5 phút; trưởng vận hành có thể xác nhận cho mở lại nếu không có sự cố khác, không tự mở chỉ vì dashboard đổi màu |

**Given** dữ liệu cập nhật lần cuối 09:53 và vẫn hiển thị 4 đơn; **When** kiểm tra lúc 10:00; **Then** dừng cấp mã mới do dữ liệu trễ, ghi nguyên nhân và tiếp tục thực hiện 8 đơn đã nhận theo cam kết. Vì quy tắc dùng “trên 12”, đúng 12 không vi phạm ngưỡng hàng chờ; tuy vậy vẫn phải thỏa điều kiện dữ liệu và quyền xác nhận. Xóa đơn cũ hoặc thu hồi mã đã cấp không khôi phục năng lực một cách có trách nhiệm mà chỉ chuyển thiệt hại sang khách.

### Đáp án Bài 4

**Các phép tính:**

```text
Trước chương trình:
Tỷ lệ hoàn tất = 190 / 200 = 95%
Tỷ lệ hủy = 10 / 200 = 5%
Hoàn tất đúng cam kết / đơn được chấp nhận = 180 / 200 = 90%
Yêu cầu hỗ trợ tồn cuối = 8 + 12 − 12 = 8

Khi chạy chương trình:
Tỷ lệ hoàn tất = 255 / 300 = 85%
Tỷ lệ hủy = 45 / 300 = 15%
Hoàn tất đúng cam kết / đơn được chấp nhận = 210 / 300 = 70%
Yêu cầu hỗ trợ tồn cuối = 8 + 36 − 20 = 24
```

Đơn hoàn tất tăng 65 đơn, khoảng 34,2%. Đơn đúng cam kết tăng 30 đơn, khoảng 16,7%. Tuy nhiên, tỷ lệ hoàn tất đúng cam kết trên đơn được chấp nhận giảm 20 điểm phần trăm, từ 90% xuống 70%; tỷ lệ hủy tăng 10 điểm phần trăm. Không diễn đạt mức giảm 20 điểm phần trăm thành giảm 20%.

**Một chuỗi giả thuyết hợp lý:** ưu đãi làm tăng nhu cầu, nhu cầu làm tải vượt khả năng phục vụ, thời gian chờ tăng, dẫn đến hủy và yêu cầu hỗ trợ tăng. Bảng số liệu phù hợp với một phần câu chuyện nhưng chưa chứng minh nguyên nhân, vì chưa đo tải thực tế và chưa loại trừ yếu tố khác.

**Một vòng cân bằng giả thuyết:** đơn đến tăng → chờ lâu hơn → khả năng khách tiếp tục đặt giảm → đơn đến bị kìm lại. Bài chưa cung cấp dữ liệu hành vi đặt lại, nên đoạn cuối của vòng cần kiểm chứng.

**Kết luận quyết định:** chưa đủ cơ sở mở rộng ngay. Có thêm đơn được phục vụ, nhưng chất lượng tương đối giảm và tồn hỗ trợ tích lũy. Chưa biết kết quả kinh tế hay giữ chân; không thể kết luận chương trình tạo giá trị bền vững. Đồng thời, cũng chưa đủ bằng chứng để nói ưu đãi là nguyên nhân duy nhất của toàn bộ thay đổi.

**Một bước tiếp theo có thể chấp nhận:** kiểm tra nút thắt, giới hạn số suất ưu đãi theo khả năng phục vụ đã xác minh, rồi thử trong phạm vi nhỏ hơn. Theo dõi đơn đúng cam kết, hủy, hàng chờ, tồn hỗ trợ, chất lượng nhóm không ưu đãi và chi phí. Thu thập dữ liệu tải theo công đoạn, điều kiện bên ngoài, biên đóng góp và hành vi quay lại khi đã đủ thời gian quan sát. Chọn ngưỡng dừng cùng vận hành trước khi thử lại, không tự đặt ngưỡng sau khi nhìn thấy kết quả.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao ranh giới đánh giá một tính năng có thể rộng hơn nhóm người nhìn thấy tính năng đó?
2. “Có 40 yêu cầu chưa giải quyết” và “giải quyết 40 yêu cầu/giờ” khác nhau thế nào? Có thể thay thế chúng khi báo cáo không?
3. Một vòng có một quan hệ ngược chiều được gọi là gì? Tại sao tên gọi đó không bảo đảm vòng phản hồi có lợi cho người dùng?
4. Vì sao chia ngẫu nhiên từng khách thành nhóm nhận và không nhận ưu đãi chưa chắc tách được ảnh hưởng của chương trình khi họ dùng chung quán?
5. Tất cả chỉ số hiện tại đều nằm trong giới hạn có đủ để kết luận chương trình tạo giá trị bền vững không? Nêu vai trò của độ trễ và lượng bằng chứng.
6. Vì sao nút tắt ưu đãi không tương đương đảo ngược toàn bộ tác động của quyết định?

<details>
<summary>Đáp án gợi ý cho câu hỏi tự kiểm tra 1–6</summary>

1. Người không thấy tính năng vẫn có thể dùng chung quán, giao hàng hoặc hỗ trợ. Vì vậy cần theo dấu nguồn lực và điểm bàn giao, nếu không một nhóm được lợi có thể làm nhóm khác chờ lâu mà phép đo bỏ sót.
2. 40 yêu cầu là lượng tích lũy tại một thời điểm; 40 yêu cầu/giờ là tốc độ dòng ra trong một khoảng. Chúng không thay thế nhau: tốc độ cao vẫn có thể đi cùng tồn tăng nếu dòng vào còn cao hơn.
3. Đó là vòng cân bằng theo cấu trúc dấu của mô hình. Nó có thể kìm nhu cầu bằng trải nghiệm xấu và khách rời đi; “cân bằng” nói về chiều phản hồi chứ không nói chất lượng kết quả.
4. Khách nhận ưu đãi tạo tải có thể làm khách đối chứng cũng chờ lâu, tức có ảnh hưởng chéo giữa các đơn vị thử. Cần cân nhắc cụm hoặc thời gian phù hợp và kiểm tra tràn ảnh hưởng, không mặc định chênh lệch hai nhóm cá nhân là toàn bộ tác động của chương trình.
5. Chưa đủ. Quay lại và chi phí khắc phục có thể xuất hiện sau cửa sổ đo; một phiên ít quan sát cũng chưa chứng minh chất lượng ổn định. Cần đủ chu kỳ, dữ liệu kinh tế và thiết kế kiểm chứng phù hợp trước khi kết luận hoặc mở rộng.
6. Tắt chỉ ngăn một nguồn nhu cầu mới, không xóa đơn, ưu đãi đã cam kết, chi phí hoặc mất niềm tin đã phát sinh. Phương án đảo ngược phải có người xử lý nghĩa vụ và hậu quả, không chỉ có công tắc tính năng.

</details>

## Checklist nghiệm thu quyết định sản phẩm

- [ ] Ghi một quyết định cụ thể gồm nhóm áp dụng, khu vực, thời gian và kết quả người dùng cần đạt.
- [ ] Liệt kê các bên và nguồn lực dùng chung, có cả nhóm không thấy tính năng nhưng có thể chịu tác động.
- [ ] Chỉ rõ điểm bàn giao, nút thắt dự kiến và bằng chứng về năng lực tại khung giờ thử.
- [ ] Vẽ chuỗi tác động hoặc vòng phản hồi; ghi chiều quan hệ, độ trễ và mũi tên còn là giả thuyết.
- [ ] Đối chiếu lượng tồn với dòng vào/ra, cùng đơn vị và khoảng thời gian; không gộp đơn hủy vào phục vụ thành công.
- [ ] Định nghĩa chỉ số kết quả và bảo vệ bằng tử số, mẫu số, trạng thái đơn, cam kết gốc và cửa sổ quan sát.
- [ ] Kiểm tra chất lượng theo nhóm chịu tác động; ghi giới hạn nếu mẫu nhỏ hoặc nhóm so sánh bị ảnh hưởng chéo.
- [ ] Chốt trước hạn mức, ngân sách và ngưỡng dừng/mở lại; kiểm tra cả trường hợp đúng bằng ngưỡng và vượt ngưỡng.
- [ ] Giao người theo dõi, quyền dừng và người xác nhận mở lại; có nhánh dữ liệu thiếu/trễ và sự cố năng lực.
- [ ] Có kế hoạch xử lý đơn đã nhận, cam kết đã cấp và khách bị ảnh hưởng sau khi dừng; đặt mốc xem lại kết quả trễ trước mở rộng.

## Ghi nhớ

- Quyết định sản phẩm tác động đến một hệ thống gồm con người, quy trình, thông tin, công nghệ và động cơ khuyến khích.
- Thành công của một bước không bảo đảm thành công của hành trình; lượng việc tăng không đồng nghĩa giá trị được thực hiện tăng tương ứng.
- Tìm hàng chờ, nút thắt, độ trễ và vòng phản hồi để thấy điều chỉ số tức thời có thể che khuất.
- Sơ đồ nhân quả là công cụ tổ chức giả thuyết. Muốn kết luận nguyên nhân, cần bằng chứng và cách kiểm chứng phù hợp.
- Đặt giới hạn, trách nhiệm và cách xử lý hậu quả trước khi triển khai. Mở rộng là một thay đổi của hệ thống, không chỉ là lặp lại thử nghiệm nhỏ.

Câu hỏi nên mang vào mỗi buổi thảo luận sản phẩm là: **“Nếu quyết định này đạt đúng chỉ số trước mắt, điều gì khác sẽ thay đổi, ai phải chịu tác động và chúng ta sẽ biết điều đó bằng cách nào?”**

## Tài liệu tham khảo

1. [Government Office for Science — An introductory systems thinking toolkit for civil servants](https://www.gov.uk/government/publications/systems-thinking-for-civil-servants/toolkit). Tra cứu cách đặt phạm vi, lập bản đồ hệ thống, vòng nhân quả, lượng tích lũy/dòng thay đổi và theo dõi can thiệp.
2. [Donella Meadows — Leverage Points: Places to Intervene in a System](https://donellameadows.org/archives/leverage-points-places-to-intervene-in-a-system/). Tra cứu điểm can thiệp vào độ trễ, thông tin, quy tắc, mục tiêu và giới hạn của việc chỉ chỉnh thông số.
3. [MIT OpenCourseWare — Introduction to System Dynamics, 15.871](https://www.ocw.mit.edu/courses/15-871-introduction-to-system-dynamics-fall-2013/). Tra cứu nền tảng mô hình hệ thống cho chiến lược, vòng phản hồi, cấu trúc lượng tích lũy/dòng thay đổi và bài học về hành vi theo thời gian.
