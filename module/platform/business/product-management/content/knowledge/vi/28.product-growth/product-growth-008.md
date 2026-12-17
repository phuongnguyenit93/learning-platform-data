# Thử nghiệm chuyển đổi từ dùng thử hoặc miễn phí sang trả phí

> **Trọng tâm bài học:** Thiết kế thử nghiệm để phân biệt tăng thanh toán ngắn hạn với chuyển đổi tạo ra khách hàng phù hợp và đóng góp bền vững. **Nguyên tắc cốt lõi:** Chốt quần thể, đơn vị phân nhóm, cửa sổ đo và quy tắc quyết định trước khi chạy; chỉ triển khai khi dữ liệu đáng tin và các chỉ số bảo vệ cùng đạt yêu cầu.

## Mục tiêu học tập

- Phân biệt mô hình miễn phí, dùng thử và ba sự kiện: bắt đầu thanh toán, thanh toán thành công, khách trả phí có chất lượng.
- Thiết kế giả thuyết có cơ chế tác động, quần thể đủ điều kiện và đơn vị phân nhóm phù hợp cách mua.
- Tính tỷ lệ chuyển đổi, mức tăng tuyệt đối, mức tăng tương đối và đóng góp trên đơn vị được phân nhóm.
- Kiểm tra độ trưởng thành của cohort, tính ổn định của phân nhóm và lỗi ghi trùng giao dịch trước khi đọc kết quả.
- Lập quy tắc triển khai, sửa hoặc dừng dựa trên độ bất định, kinh tế và chỉ số bảo vệ sau mua.

Một sản phẩm có thể giúp nhiều người giải quyết vấn đề nhưng vẫn chưa tạo ra doanh thu đủ bền vững. Ngược lại, một thay đổi có thể làm số lần thanh toán tăng trong tuần đầu nhưng kéo theo hoàn tiền, bỏ dùng và mất niềm tin. Thử nghiệm chuyển đổi cần phân biệt được hai tình huống đó.

Trong quản lý sản phẩm, mục tiêu của thử nghiệm này là kiểm chứng **ai sẵn lòng trả tiền, cho giá trị nào, ở thời điểm nào và với trải nghiệm mua ra sao**. Kết quả giúp nhóm điều chỉnh định vị, giới hạn gói miễn phí, hành trình dùng thử và thứ tự ưu tiên phát triển. Nút nâng cấp chỉ là một điểm trong cả hành trình.

Sau bài học, người học có thể thiết kế một thử nghiệm có đối chứng, định nghĩa đúng tỷ lệ chuyển đổi, đặt chỉ số bảo vệ và quyết định có nên triển khai dựa trên cả giá trị cho khách hàng lẫn kết quả kinh doanh.

## 1. Phân biệt miễn phí, dùng thử và sự kiện trả phí

### Miễn phí lâu dài và dùng thử có thời hạn

| Mô hình | Người dùng nhận được gì? | Động lực chuyển đổi cần kiểm chứng | Rủi ro khi diễn giải |
|---|---|---|---|
| Freemium, gói miễn phí lâu dài | Một phần giá trị không bị giới hạn thời gian | Nhu cầu đã vượt giới hạn hoặc tính năng trả phí giải quyết vấn đề quan trọng hơn | Người dùng miễn phí hài lòng có thể không phải khách hàng mục tiêu của gói trả phí |
| Dùng thử không yêu cầu phương thức thanh toán | Quyền truy cập tạm thời, phải chủ động mua để tiếp tục | Đã nhận ra giá trị và chấp nhận bỏ công hoàn tất thanh toán | Hết thời gian trước khi đạt giá trị có thể bị hiểu nhầm là không muốn trả tiền |
| Dùng thử có phương thức thanh toán và cơ chế thu tiền sau thử | Quyền truy cập tạm thời kèm điều kiện thanh toán được công bố rõ | Giá trị đủ lớn để người dùng tiếp tục theo điều kiện đã đồng ý | Thu tiền do người dùng quên hủy có thể làm số chuyển đổi đẹp lên nhưng không phản ánh hài lòng |
| Bán hàng hỗ trợ cho nhóm hoặc doanh nghiệp | Trải nghiệm dùng thử kết hợp đánh giá và mua theo quy trình tổ chức | Cả người sử dụng lẫn người quyết định ngân sách nhìn thấy giá trị | Thời gian phê duyệt, hợp đồng và lịch mua sắm có thể dài hơn cửa sổ thử nghiệm |

Không gộp các mô hình trên vào một tỷ lệ chung rồi dùng tỷ lệ đó làm chuẩn cho mọi sản phẩm. Ngay trong một sản phẩm, khách tự mua và khách có nhân viên bán hàng hỗ trợ cũng có thể cần thiết kế riêng.

### Ba sự kiện thường bị nhầm

- **Bắt đầu thanh toán:** người dùng mở biểu mẫu hoặc chọn gói.
- **Thanh toán thành công:** hệ thống thanh toán xác nhận đã thu tiền theo định nghĩa thống nhất. Yêu cầu xác thực thẻ hoặc giao dịch đang chờ chưa đủ điều kiện.
- **Khách trả phí có chất lượng:** đã thanh toán và tiếp tục nhận giá trị, với hoàn tiền và chi phí phục vụ ở mức chấp nhận được.

Một lần nhấn nút không phải doanh thu. Một lần thu tiền cũng chưa chứng minh khả năng giữ khách hay giá trị vòng đời.

## 2. Tìm nút thắt trước khi chọn biến thể

Bắt đầu bằng hành trình từ vấn đề đến quyết định mua:

```mermaid
flowchart TD
    A["Đủ điều kiện trải nghiệm"] --> B["Đạt hành động tạo giá trị đầu tiên"]
    B --> C["Hiểu nhu cầu mà gói trả phí đáp ứng"]
    C --> D["Xem đề nghị nâng cấp phù hợp"]
    D --> E["Chọn gói"]
    E --> F["Thanh toán thành công"]
    E --> G["Giao dịch lỗi hoặc đang chờ"]
    G --> H["Sửa lỗi hoặc hoàn tất xác thực"]
    H --> E
    F --> I["Tiếp tục sử dụng"]
    I --> J["Gia hạn hoặc mua lại"]
    I --> K["Hủy hoặc hoàn tiền: kiểm tra kỳ vọng"]
```

Với từng đoạn, kết hợp dữ liệu hành vi, phỏng vấn và phản hồi hỗ trợ. Dữ liệu cho biết chỗ nào rơi rụng; trao đổi với người dùng giúp hình thành giả thuyết về nguyên nhân. Cả hai đều chưa tự chứng minh quan hệ nhân quả.

| Quan sát | Giả thuyết cần kiểm chứng | Hướng thử nghiệm hợp lý | Chỉ số dễ gây hiểu nhầm |
|---|---|---|---|
| Nhiều người hết hạn thử nhưng chưa hoàn thành tác vụ cốt lõi | Họ chưa chạm tới giá trị trong thời gian có sẵn | Hướng dẫn theo công việc cần làm, dữ liệu mẫu hoặc hỗ trợ thiết lập | Chỉ đếm số người bắt đầu dùng thử |
| Người dùng hoạt động đều nhưng không hiểu khác biệt giữa hai gói | Định vị giá trị trả phí chưa rõ | Đề nghị nâng cấp gắn với lợi ích và mức sử dụng thực tế | Lượt xem trang giá tăng do xuất hiện dày hơn |
| Nhiều người mở thanh toán rồi bỏ | Có bước khó hiểu hoặc lỗi giao dịch | Làm rõ tổng tiền, chu kỳ thanh toán, khắc phục bước nhập liệu | Chỉ đo số lần bấm thanh toán |
| Chuyển đổi ban đầu tốt nhưng hoàn tiền cao | Kỳ vọng trước mua khác trải nghiệm sau mua | Mô tả quyền lợi rõ hơn, cho xem trước kết quả thực tế | Doanh thu gộp ngày đầu |
| Nhóm sử dụng tích cực nhưng chưa có người mua | Người dùng không nắm ngân sách hoặc chưa thuyết phục được người duyệt | Bản tóm tắt giá trị cho người duyệt, hỗ trợ quy trình mua | Tỷ lệ nâng cấp trên từng thành viên |

Không mặc định tỷ lệ thấp đồng nghĩa với giá quá cao. Giảm giá không sửa được một vấn đề mà sản phẩm chưa giải quyết tốt. Cũng không nên làm gói miễn phí mất giá trị chỉ để ép chuyển đổi nếu điều đó phá vỡ vai trò thu hút và lan truyền của nó.

## 3. Viết giả thuyết có cơ chế tác động

Một giả thuyết đủ rõ có năm thành phần:

> Với **nhóm đủ điều kiện cụ thể**, nếu thay đổi **một yếu tố hoặc một gói can thiệp đã xác định**, thì **kết quả chính trong cửa sổ đo** sẽ thay đổi, vì **cơ chế tác động dự kiến**, trong khi **các chỉ số bảo vệ** không xấu đi quá mức đã đặt.

Ví dụ cho một sản phẩm quản lý công việc nhóm:

> Với workspace miễn phí đã cộng tác thực sự và lần đầu chạm giới hạn dự án, thay thông điệp nâng cấp chung bằng bản tóm tắt lợi ích gắn với mức sử dụng sẽ tăng tỷ lệ workspace thanh toán trong 28 ngày. Giả thuyết là người quyết định mua sẽ hiểu rõ hơn giá trị của gói Pro. Giá, quyền lợi và quy trình thanh toán giữ nguyên; hoàn tiền, lỗi thanh toán và mức sử dụng cốt lõi là các chỉ số bảo vệ.

Giả thuyết này khác với “làm màn nâng cấp hấp dẫn hơn”. Nó cho phép nhóm kiểm tra xem sự rõ ràng về giá trị có thực sự thay đổi hành vi hay không.

Nếu cùng lúc đổi thông điệp, giá, giới hạn miễn phí và thời gian thử, kết quả chỉ cho biết tác động của **cả gói thay đổi**. Muốn biết yếu tố nào tạo hiệu quả, cần thử nghiệm tách biệt hoặc thiết kế nhiều yếu tố có đủ lưu lượng và năng lực phân tích. Không tự gán toàn bộ kết quả cho một thành phần thuận mắt nhất.

### Một danh sách ý tưởng có thứ tự

Ưu tiên ý tưởng theo bằng chứng về nút thắt, phạm vi người bị ảnh hưởng, giá trị kỳ vọng, công sức và rủi ro. Chẳng hạn:

1. Sửa lỗi thanh toán đã tái hiện được: đây có thể là việc sửa lỗi cần làm ngay, không nhất thiết giữ lỗi cho nhóm đối chứng.
2. Thử thông điệp nêu lợi ích tại thời điểm nhu cầu xuất hiện: chi phí triển khai nhỏ, cơ chế tương đối rõ.
3. Thử cấu trúc gói hoặc giá: có thể tác động lớn nhưng cần cân nhắc dài hạn, tính nhất quán của lời chào bán và sự công bằng với khách hàng.

Không chọn thử nghiệm chỉ vì dễ làm hoặc vì từng hiệu quả ở sản phẩm khác.

## 4. Xác định mẫu số và cửa sổ đo trước khi chạy

### Tỷ lệ chuyển đổi chính

Đối với thiết kế phân nhóm tại thời điểm đủ điều kiện:

```text
Conversion_28d =
  Số đơn vị được phân nhóm có ít nhất một thanh toán thành công
  trong 28 ngày kể từ thời điểm phân nhóm
  / Tổng số đơn vị đủ điều kiện đã được phân nhóm
```

Mỗi đơn vị chỉ đóng góp tối đa một lần vào tử số chuyển đổi, dù trả tiền nhiều lần. Doanh thu là chỉ số riêng và có thể cộng nhiều giao dịch hợp lệ.

Phân tích chính giữ đơn vị trong nhánh đã được gán ban đầu, kể cả khi họ không thấy thông điệp hoặc không mở thanh toán. Đây là cách tiếp cận theo phân nhóm ban đầu, thường gọi là **intention-to-treat**. Nó đo tác động của việc triển khai chính sách cho quần thể mục tiêu, thay vì chỉ đo những người đã phản hồi với chính sách.

### Vì sao chỉ chia cho người xem trang giá có thể sai?

Giả sử biến thể B khiến nhiều người ít sẵn lòng mua đi vào trang giá hơn. Tỷ lệ mua trên người xem trang giá có thể giảm dù tổng số khách trả phí trên người đủ điều kiện tăng. Chiều ngược lại cũng xảy ra nếu B chỉ thu hút một nhóm nhỏ vốn rất muốn mua.

Tỷ lệ theo từng bước vẫn hữu ích để chẩn đoán. Nhưng khi bước đó chịu tác động của biến thể, mẫu số thay đổi theo điều trị và không còn đại diện cho cùng một nhóm ban đầu. Không dùng tỷ lệ này thay thế chỉ số nhân quả chính.

### Cửa sổ thời gian và độ trưởng thành của cohort

Một cohort là nhóm đơn vị có chung mốc bắt đầu theo dõi. Nếu đo chuyển đổi trong 28 ngày, mọi workspace trong phân tích chính phải có đủ 28 ngày quan sát, hoặc phải dùng phương pháp xử lý thời gian theo dõi chưa đầy đủ đã định trước.

Ví dụ: ngừng nhận workspace mới vào cuối ngày 30 không có nghĩa là ngày 31 đã đọc được Conversion_28d cho toàn bộ mẫu. Workspace cuối cùng vẫn cần hoàn tất cửa sổ riêng của nó. Nếu hoàn tiền và mức sử dụng sau mua được đo đến ngày 60, quyết định triển khai đầy đủ có thể phải chờ thêm.

Khi thử thời gian dùng thử 14 ngày so với 21 ngày:

- Dùng cùng mốc bắt đầu phân nhóm và một cửa sổ chung đủ dài nếu muốn so sánh xác suất trả phí sau cùng một khoảng thời gian.
- Theo dõi thêm độ trễ đến thanh toán và chi phí phục vụ miễn phí.
- Có thể xem “mua trong bảy ngày sau hết thử” như chẩn đoán, nhưng hai nhánh khi đó có mốc lịch sử khác nhau. Không gọi đó là cùng một Conversion_28d.
- Không kết luận thời gian thử dài hơn kém hiệu quả chỉ vì nhiều người ở nhánh đó chưa đến hạn quyết định.

## 5. Chọn đơn vị phân nhóm phù hợp với cách sản phẩm được mua

Nguyên tắc thực tế: phân nhóm ở cấp có thể nhận can thiệp độc lập và hạn chế lan truyền giữa hai nhánh.

| Sản phẩm hoặc cách mua | Đơn vị thường phù hợp | Lý do |
|---|---|---|
| Công cụ cá nhân, mỗi tài khoản mua độc lập | Tài khoản | Một người không nên đổi nhánh khi đổi thiết bị |
| Công cụ cộng tác, trả tiền theo workspace | Workspace hoặc tổ chức | Các thành viên cùng chia sẻ giới hạn, quyền lợi và quyết định mua |
| Bán hàng doanh nghiệp | Tài khoản doanh nghiệp, có thể cần thiết kế theo cụm | Một đề nghị gửi cho người mua có thể ảnh hưởng toàn bộ người dùng trong công ty |

Nếu phân nhóm theo workspace, không coi mỗi thành viên là một quan sát độc lập để tính độ bất định. Nếu nhiều workspace thuộc cùng tổ chức và dùng chung người mua, cũng phải đánh giá nguy cơ hai nhánh ảnh hưởng lẫn nhau. Số lượt xem lớn không thay thế được số đơn vị độc lập.

Việc phân nhóm cần ổn định qua các phiên. Người đã nhận lời chào B không nên thấy giá hoặc quyền lợi A khi đăng nhập lại. Khách đang trả phí, tài khoản thử nội bộ, bot và các trường hợp không thuộc quần thể cần được loại theo quy tắc xác định **trước khi** quan sát kết quả, không loại tùy ý sau đó.

Cần xem cả những thử nghiệm khác đang chạy. Một chương trình giảm giá hoặc chiến dịch email đồng thời có thể tạo tương tác với thông điệp nâng cấp. Có thể phân tách lưu lượng, phân lớp thiết kế hoặc ghi rõ cách phân tích tương tác; không giả định mọi thử nghiệm tự độc lập.

## 6. Lập bộ chỉ số đủ để ra quyết định

### Chỉ số chính, chỉ số chẩn đoán và chỉ số bảo vệ

| Vai trò | Ví dụ | Dùng để làm gì? |
|---|---|---|
| Chính | Workspace trả phí trong 28 ngày trên workspace được phân nhóm | Trả lời giả thuyết đã cam kết |
| Chẩn đoán | Đạt giá trị đầu tiên, xem đề nghị, bắt đầu thanh toán, lỗi từng bước | Giải thích cơ chế và tìm nơi cần sửa |
| Kinh tế | Doanh thu ròng hoặc đóng góp sau chi phí biến đổi trên đơn vị được phân nhóm | Kiểm tra tăng chuyển đổi có tạo giá trị kinh doanh không |
| Bảo vệ trải nghiệm | Tác vụ cốt lõi thành công, lỗi, yêu cầu hỗ trợ, mức khó chịu do thông báo | Hạn chế tổn hại cho người sử dụng |
| Bảo vệ sau mua | Hoàn tiền trên đơn vị được phân nhóm, còn trả phí và hoạt động ở mốc chung | Tránh mua rồi hối tiếc hoặc mua nhưng không dùng |

Không có một bộ chỉ số đúng cho mọi sản phẩm. Chọn ít chỉ số quyết định, với định nghĩa và vai trò rõ ràng. Microsoft Research phân biệt chỉ số chất lượng dữ liệu với chỉ số bảo vệ trải nghiệm; chất lượng đo lường là điều kiện để tin các thay đổi trên bảng kết quả. [Nguồn về phân loại chỉ số trong thử nghiệm](https://www.microsoft.com/en-us/research/articles/patterns-of-trustworthy-experimentation-during-experiment-stage/).

### Đo kinh tế trên cùng một quần thể

```text
Đóng góp_H trên đơn vị được phân nhóm =
  (Doanh thu trong H ngày
   - Hoàn tiền và các khoản điều chỉnh đã quy định
   - Chi phí biến đổi liên quan trong cùng H ngày)
  / Số đơn vị được phân nhóm
```

H là một cửa sổ cố định tính từ lúc phân nhóm. Cần thống nhất dùng doanh thu ghi nhận hay tiền thực thu, thuế và phí được xử lý thế nào, chi phí nào thuộc phạm vi tính. Nếu doanh thu đã trừ hoàn tiền thì không trừ thêm lần nữa. Chỉ số đóng góp này chưa phải lợi nhuận đầy đủ nếu chưa tính chi phí cố định.

Ưu đãi giảm giá có thể tăng số khách trả phí nhưng làm đóng góp trên mỗi người đủ điều kiện giảm. Giá trị đơn hàng trung bình cũng có thể tăng chỉ vì nhóm khách mua thay đổi. Vì vậy nên đọc các chỉ số có mẫu số là toàn bộ đơn vị được phân nhóm, không chỉ người đã mua.

Không suy ra giá trị vòng đời từ vài tuần dữ liệu rồi coi là sự thật. Nếu dùng mô hình dự báo, tách phần đã quan sát khỏi phần ước tính và ghi rõ giả định về gia hạn, chi phí và tỷ lệ rời bỏ.

### Đặt giới hạn có thể kiểm tra

“Không ảnh hưởng xấu đến người dùng” quá mơ hồ. Một quy tắc rõ hơn là: mức tăng xác suất hoàn tiền trong 60 ngày trên workspace được phân nhóm không vượt quá 0,3 điểm phần trăm, với tiêu chuẩn độ bất định đã định trước.

Cần đủ cỡ mẫu để đánh giá chỉ số bảo vệ quan trọng. “Không thấy khác biệt có ý nghĩa thống kê” không có nghĩa đã chứng minh an toàn. Một thử nghiệm nhỏ có thể không phát hiện mức giảm đáng lo. Với chỉ số cần bảo vệ, nhóm có thể đặt biên không thua kém và yêu cầu giới hạn khoảng tin cậy nằm trong biên cho phép.

## 7. Cỡ mẫu, thời gian chạy và cách dừng

Trước khi bật thử nghiệm, xác định:

- Tỷ lệ chuyển đổi nền từ cohort có đặc điểm tương tự.
- Mức tác động nhỏ nhất đáng quan tâm về kinh doanh và mức tác động dùng để thiết kế cỡ mẫu.
- Mức sai lầm loại I và lực kiểm định dự kiến. Sai lầm loại I là kết luận có tác động khi thực tế không có; lực kiểm định là khả năng phát hiện mức tác động đã chọn khi nó thực sự tồn tại.
- Số nhánh, tỷ lệ phân bổ, số đơn vị độc lập có thể nhận mỗi ngày và các chỉ số bảo vệ cần đủ độ nhạy.
- Thời gian nhận mẫu, thời gian chờ cửa sổ kết quả, các chu kỳ hành vi cần bao phủ và quy tắc xử lý dữ liệu đến trễ.

Cải thiện từ 8% lên 9,5% là tăng **1,5 điểm phần trăm**, tương đương **18,75% tương đối**. Hai cách biểu diễn này không thể thay thế nhau khi nhập công cụ tính cỡ mẫu. Mức tác động càng nhỏ thường đòi hỏi nhiều quan sát hơn nếu các điều kiện khác giữ nguyên.

Không có quy tắc “chạy bảy ngày là đủ” cho mọi thử nghiệm. Một sản phẩm có ít workspace mới và quy trình duyệt mua dài có thể cần lâu hơn nhiều. Nếu lưu lượng không đủ, giảm số nhánh, tập trung vào can thiệp có cơ chế mạnh hơn hoặc dùng nghiên cứu định tính để thu hẹp giả thuyết. Không hạ chuẩn kết luận chỉ để có một phương án thắng.

### Dừng theo thiết kế, không dừng khi bảng số đẹp

Với kiểm định cỡ mẫu cố định, không liên tục nhìn p-value rồi dừng ngay khi vượt ngưỡng mong muốn. Việc kiểm tra nhiều lần và chọn thời điểm thuận lợi làm tăng nguy cơ kết luận sai. Nếu cần ra quyết định liên tục, dùng phương pháp tuần tự phù hợp với quy tắc đã thiết kế, không chỉ đổi tên báo cáo thành “theo dõi thời gian thực”.

Theo dõi an toàn và chất lượng dữ liệu vẫn cần diễn ra trong khi chạy. Lỗi thu tiền, hiển thị sai điều kiện hoặc mất khả năng hủy là lý do can thiệp ngay theo quy tắc an toàn. Một lần dừng vì sự cố không tự biến phần dữ liệu còn lại thành thử nghiệm xác nhận thành công.

## 8. Chuẩn bị đo lường trước khi phát hành

Một kế hoạch sự kiện tối thiểu có thể gồm:

| Sự kiện hoặc bảng dữ liệu | Thuộc tính cần thiết | Lưu ý |
|---|---|---|
| `experiment_assigned` | experiment_id, variant, workspace_id, assigned_at, eligibility_version | Ghi nhận phân nhóm trước khi hiển thị khác biệt |
| `upgrade_offer_viewed` | workspace_id, variant, offer_version, occurred_at | Tách việc được gán nhánh khỏi thực sự xem đề nghị |
| `checkout_started` | workspace_id, checkout_id, plan_id, occurred_at | Một workspace có thể thử nhiều lần |
| `payment_succeeded` | workspace_id, payment_id, amount, currency, occurred_at | Lấy trạng thái đáng tin cậy từ hệ thống thanh toán phía máy chủ |
| `refund_completed` | payment_id, amount, occurred_at | Hoàn một phần và hoàn toàn phải được định nghĩa rõ |
| Trạng thái quyền truy cập và hoạt động | workspace_id, entitlement, core_value_event, occurred_at | Dùng để đo kết quả sau mua tại mốc chung |

Không đưa số thẻ, nội dung ghi chú riêng tư hoặc dữ liệu không cần thiết vào sự kiện. Dùng mã định danh với quyền truy cập phù hợp và chỉ giữ dữ liệu cần cho mục đích đo.

### Những kiểm tra không nên bỏ qua

1. **Không ghi trùng:** webhook thanh toán gửi lại không làm số khách trả phí hoặc doanh thu tăng hai lần. Dùng mã giao dịch và quy tắc cập nhật trạng thái.
2. **Thứ tự thời gian:** phân nhóm phải có trước can thiệp; xử lý thống nhất múi giờ và sự kiện đến trễ.
3. **Đúng gán danh tính:** đổi thiết bị hoặc đổi thành viên quản trị không làm workspace chuyển nhánh.
4. **Đủ dữ liệu cả hai nhánh:** một lỗi ghi nhận riêng ở B có thể tạo ra “cải thiện” giả.
5. **Đúng tỷ lệ phân bổ dự kiến:** kiểm tra sample ratio mismatch, tức lệch tỷ lệ mẫu vượt mức có thể giải thích hợp lý bằng dao động ngẫu nhiên. Không yêu cầu 50/50 phải có số lượng bằng tuyệt đối.
6. **Thử đường đi đầu cuối:** xem đề nghị, thanh toán, hủy và hoàn tiền đều được kiểm tra trong môi trường phù hợp trước khi mở rộng lưu lượng.

Lệch mẫu là tín hiệu cần điều tra cách phân nhóm, lọc dữ liệu hoặc ghi nhận, không phải thứ sửa bằng cách tùy tiện xóa bớt người ở nhánh đông hơn. Microsoft Research xem SRM là một kiểm tra quan trọng về độ đáng tin của thử nghiệm. [Nguồn về chẩn đoán SRM](https://www.microsoft.com/en-us/research/articles/diagnosing-sample-ratio-mismatch-in-a-b-testing/).

Nếu hạ tầng phân nhóm mới, có thể chạy A/A: hai nhánh nhận cùng trải nghiệm để kiểm tra đường đo. A/A không chứng minh hệ thống sẽ luôn đúng, nhưng giúp phát hiện lỗi trước khi diễn giải tác động của thay đổi sản phẩm.

## 9. Sản phẩm mẫu: làm rõ giá trị tại thời điểm nâng cấp

Toàn bộ dữ liệu dưới đây là **giả lập cho học tập**, không phải chuẩn thị trường hoặc kết quả của một doanh nghiệp.

### Thiết kế đã thống nhất trước khi chạy

Sản phẩm quản lý công việc nhóm có gói miễn phí và gói Pro. Hai nhánh giữ nguyên giá, quyền lợi, giới hạn miễn phí và quy trình thanh toán.

- **Quần thể:** workspace chưa từng trả phí, đã có ít nhất một hoạt động cộng tác tạo giá trị và lần đầu chạm giới hạn dự án miễn phí. Điều kiện được kiểm tra trước khi hiển thị biến thể.
- **Đơn vị phân nhóm:** workspace, tỷ lệ 50/50, gán ổn định. Giả định các workspace trong ví dụ độc lập; trường hợp nhiều workspace dùng chung người mua đã được xử lý trong thiết kế.
- **A:** lời mời nâng cấp chung.
- **B:** cùng vị trí đề nghị, thêm bản tóm tắt giá trị theo mức sử dụng thực tế và quyền lợi liên quan của Pro. Không đưa ra dự đoán tiết kiệm thời gian nếu chưa có căn cứ.
- **Chính:** Conversion_28d trên toàn bộ workspace được phân nhóm.
- **Bảo vệ:** hoàn tiền trong 60 ngày trên toàn bộ workspace được phân nhóm; lỗi thanh toán; hoạt động cốt lõi.
- **Kinh tế:** đóng góp trong 60 ngày trên workspace được phân nhóm.
- **Theo dõi sau mua:** còn quyền truy cập trả phí ở ngày 60 và có ít nhất một hoạt động tạo giá trị trong ngày 54–60, tính trên toàn bộ workspace được phân nhóm.
- **Quy tắc triển khai:** chất lượng dữ liệu đạt; ước lượng tăng chuyển đổi ít nhất 1 điểm phần trăm và khoảng tin cậy 95% hai phía không chứa 0; giới hạn trên 95% một phía của mức tăng hoàn tiền nhỏ hơn 0,3 điểm phần trăm; kết quả kinh tế và các chỉ số bảo vệ còn lại đáp ứng tiêu chuẩn đã thống nhất.

Cỡ mẫu và thời gian chạy phải được thiết kế cho cả quy tắc chính lẫn chỉ số bảo vệ. Quy tắc ở đây là minh họa, không phải ngưỡng áp dụng mặc định cho mọi sản phẩm.

### Dữ liệu khi tất cả cửa sổ quan sát đã trưởng thành

Giả định việc kiểm tra phân nhóm, ghi nhận, sự kiện đến trễ và tính độc lập đều đạt yêu cầu. Mỗi workspace được quan sát đủ 60 ngày từ lúc phân nhóm.

| Chỉ tiêu | A | B |
|---|---:|---:|
| Workspace được phân nhóm | 4.000 | 4.000 |
| Có thanh toán thành công trong 28 ngày | 320 | 380 |
| Có ít nhất một khoản hoàn tiền trong 60 ngày | 12 | 34 |
| Còn trả phí và có hoạt động theo định nghĩa ở ngày 60 | 280 | 315 |
| Đóng góp 60 ngày, đã trừ hoàn tiền và chi phí biến đổi theo quy tắc chung | 45.600.000 đồng | 46.200.000 đồng |

Các khoản tiền ở hàng cuối là số tổng hợp được cung cấp cho bài tập, không phải suy ra chỉ từ số người mua. Chúng bao gồm doanh thu thực tế trong cửa sổ, hoàn tiền và chi phí trong cùng phạm vi đã thống nhất; không cộng lại hoàn tiền thêm lần nữa.

### Đọc lần lượt, không nhảy thẳng đến “B thắng”

**Chuyển đổi:**

```text
A = 320 / 4.000 = 8,00%
B = 380 / 4.000 = 9,50%
Chênh lệch tuyệt đối = 1,50 điểm phần trăm
Mức tăng tương đối = (9,50% - 8,00%) / 8,00% = 18,75%
```

Với hai nhóm độc lập và xấp xỉ mẫu lớn, sai số chuẩn của chênh lệch tỷ lệ có thể được minh họa bằng:

```text
SE = sqrt[pA × (1 - pA) / nA + pB × (1 - pB) / nB]
   ≈ 0,00632
Khoảng tin cậy 95% xấp xỉ:
  (pB - pA) ± 1,96 × SE
  ≈ [0,00262; 0,02738]
  ≈ [0,26; 2,74] điểm phần trăm
```

Đây là xấp xỉ để hiểu cách đọc kết quả, không thay thế phương pháp suy luận đã chọn trong kế hoạch. Với dữ liệu thưa, phân nhóm theo cụm hoặc phân phối khác, cần phương pháp phù hợp. NIST trình bày nhiều cách xây khoảng tin cậy cho chênh lệch hai tỷ lệ. [Tài liệu về khoảng tin cậy chênh lệch tỷ lệ](https://itl.nist.gov/div898/software/dataplot/refman1/auxillar/diffprop.htm).

Ở ví dụ này, bằng chứng hỗ trợ tác động dương đối với chuyển đổi và ước lượng điểm vượt 1 điểm phần trăm. Tuy nhiên, cận dưới chỉ khoảng 0,26 điểm phần trăm: chưa thể nói thử nghiệm chứng minh mức tăng tối thiểu 1 điểm phần trăm. Đó là một tuyên bố mạnh hơn quy tắc minh họa đã đặt.

**Hoàn tiền:**

```text
A = 12 / 4.000 = 0,30%
B = 34 / 4.000 = 0,85%
Chênh lệch = +0,55 điểm phần trăm
```

Chênh lệch quan sát đã cao hơn biên cho phép +0,3 điểm phần trăm. Giới hạn trên một phía còn cao hơn ước lượng điểm, nên không đáp ứng yêu cầu chứng minh mức tăng nằm dưới biên. Không cần đợi chỉ số này có p-value “đẹp” theo một phép kiểm định khác mới xem đây là vấn đề cho quyết định triển khai. Tuy vậy, cũng không nên chuyển từ việc chưa đạt tiêu chuẩn an toàn sang khẳng định đã chứng minh chính xác mức tổn hại dài hạn.

Nếu chia hoàn tiền cho người đã mua, A là 3,75% và B khoảng 8,95%. Đây là mô tả hữu ích cho vận hành, nhưng hai tập người mua là kết quả sau can thiệp và có thể khác nhau về thành phần. Không diễn giải phép so sánh có điều kiện này như tác động thuần túy lên cùng một nhóm khách.

**Kết quả sau mua trên toàn bộ mẫu:**

```text
A = 280 / 4.000 = 7,000%
B = 315 / 4.000 = 7,875%
Chênh lệch = +0,875 điểm phần trăm
```

B có thêm workspace vừa trả phí vừa hoạt động tại mốc đo. Đó là tín hiệu tích cực, nhưng vẫn cần độ bất định và kết quả bảo vệ khác trước khi quyết định. Tỷ lệ 280/320 hoặc 315/380 chỉ mô tả những người đã chuyển đổi trong từng nhánh, không thay thế chỉ số trên toàn bộ mẫu.

**Kinh tế:**

```text
A = 45.600.000 / 4.000 = 11.400 đồng/workspace
B = 46.200.000 / 4.000 = 11.550 đồng/workspace
Tăng quan sát = 150 đồng/workspace, khoảng 1,32%
```

Tăng chuyển đổi 18,75% tương đối chỉ đi kèm tăng đóng góp quan sát khoảng 1,32%. Hơn nữa, chỉ có tổng tiền thì chưa đủ để tính độ bất định của chênh lệch: cần dữ liệu đóng góp theo đơn vị hoặc thông tin phân phối thích hợp. Không được lấy số tiền tổng lớn làm bằng chứng thống kê.

**Quyết định phù hợp:** chưa triển khai B cho toàn bộ quần thể. Giữ A, tìm nguyên nhân hoàn tiền và xem chi phí nào tăng; dùng phỏng vấn và phân tích chẩn đoán để sửa giả thuyết. Nếu có biến thể mới, chạy một thử nghiệm xác nhận mới. Không bỏ chỉ số hoàn tiền khỏi báo cáo chỉ vì chuyển đổi đã tăng.

### Sản phẩm đầu ra: bản ghi quyết định và tiêu chí nghiệm thu

Đây là bản ghi hoàn chỉnh cho quyết định **không mở rộng B** của ca giả lập, không phải phê duyệt phát hành thật:

| Thành phần bản ghi | Nội dung đã điền |
|---|---|
| Câu hỏi quyết định | Bản tóm tắt giá trị có giúp workspace mua Pro mà không làm chất lượng chuyển đổi suy giảm không? |
| Dữ liệu hợp lệ | 4.000 workspace mỗi nhánh; mọi đơn vị đủ 60 ngày; các kiểm tra phân nhóm và ghi nhận đã đạt theo giả định của ca |
| Kết quả chính | Tăng 1,50 điểm phần trăm; khoảng tin cậy 95% xấp xỉ [0,26; 2,74] điểm phần trăm; đạt quy tắc chính đã nêu |
| Rào chắn quyết định | Mức tăng hoàn tiền quan sát +0,55 điểm phần trăm đã vượt biên +0,30; không đạt tiêu chuẩn bảo vệ |
| Kinh tế và giới hạn | Đóng góp tăng quan sát 150 đồng/workspace; chưa đủ dữ liệu theo workspace để lượng hóa độ bất định |
| Quyết định | Không triển khai B đại trà; giữ trải nghiệm A làm mặc định cho lưu lượng mới |
| Việc tiếp theo và vai trò phụ trách | PM phối hợp hỗ trợ khách hàng phân loại nguyên nhân hoàn tiền; người phân tích kiểm tra đóng góp theo đơn vị; nhóm sản phẩm sửa thông điệp dựa trên bằng chứng |
| Điều kiện xem xét lại | Một biến thể mới phải có kế hoạch xác nhận mới, kiểm tra chất lượng dữ liệu và đánh giá đủ chỉ số bảo vệ; không đổi tiêu chuẩn của lượt đã chạy |

Các tiêu chí dưới đây giúp người triển khai kiểm tra quyết định và đường đo, kể cả trường hợp biên:

| Mã | Given — dữ kiện | When — tình huống | Then — kết quả phải đạt |
|---|---|---|---|
| AC1 | Workspace đã được gán B tại lần đầu đủ điều kiện | Thành viên khác hoặc cùng người dùng mở lại trên thiết bị khác | Vẫn dùng nhánh B đã lưu; không phân nhóm lại và không nhân đôi mẫu số |
| AC2 | Một `payment_id` đã xác nhận thành công | Hệ thống nhận lại cùng thông báo giao dịch | Chỉ tính một giao dịch vào doanh thu và tối đa một chuyển đổi cho workspace |
| AC3 | Workspace mua trong 28 ngày rồi được hoàn tiền vào ngày 45 | Tổng hợp báo cáo tại ngày 60 từ lúc phân nhóm | Giữ chuyển đổi ban đầu trong Conversion_28d; đồng thời tính hoàn tiền trong 60 ngày và điều chỉnh đóng góp đúng một lần |
| AC4 | Chuyển đổi đạt nhưng tiêu chuẩn bảo vệ hoàn tiền không đạt | PM duyệt báo cáo mở rộng | Ghi quyết định không mở rộng; không thay mẫu số hoặc bỏ chỉ số bảo vệ để đổi kết luận |

**Vì sao chọn thiết kế này?** (1) Gán ở cấp workspace giữ lời chào nhất quán cho các thành viên cùng quyết định mua. (2) Cố định giá, quyền lợi và quy trình thanh toán giúp kết quả kiểm chứng riêng giả thuyết làm rõ giá trị thay vì cả gói thay đổi. (3) Dùng toàn bộ workspace được phân nhóm làm mẫu số tránh lựa chọn lại người đã xem trang giá hoặc đã mua. (4) Cửa sổ 60 ngày và rào chắn hoàn tiền buộc quyết định xét cả hậu quả sau mua, không chỉ giao dịch ban đầu.

**Nhánh ngoại lệ bổ sung:** Nếu workspace cuối chưa đủ 60 ngày, bản ghi phải đổi trạng thái đọc kết quả thành “chưa trưởng thành”, không điền số liệu thiếu như bằng 0 để phê duyệt. Nếu phát hiện sự cố thu tiền trong lúc chờ, áp dụng quy tắc dừng an toàn ngay; việc chưa đủ cửa sổ không phải lý do tiếp tục gây lỗi.

## 10. Những biến thể thường đáng cân nhắc

Các lựa chọn sau cần xuất phát từ nút thắt đã tìm thấy, không phải một danh sách phải thử hết.

### Làm rõ giá trị gói trả phí

Thay danh sách tính năng bằng lợi ích gắn với tác vụ mà người dùng đang cố hoàn thành. Giữ thông tin chính xác, nêu giới hạn và điều kiện quan trọng. Theo dõi việc người dùng có hiểu hơn hay chỉ bị thu hút bởi cách trình bày.

### Thời điểm đề nghị nâng cấp

So sánh lời mời khi vừa đăng ký với lời mời sau khi người dùng đã nhận giá trị hoặc chạm một nhu cầu thật. Cần đo trên quần thể được phân nhóm từ mốc thống nhất, vì việc chỉ phân tích người “đã đạt giá trị” sau can thiệp có thể chọn những nhóm khác nhau.

### Hành trình đạt giá trị trong giai đoạn thử

Thử hướng dẫn thiết lập, mẫu có thể sử dụng ngay hoặc tiến trình hoàn thành tác vụ. Chọn hành động kích hoạt gắn với giá trị thực tế; không dùng việc hoàn thành một bảng hướng dẫn làm đích cuối nếu nó không giúp người dùng giải quyết vấn đề.

### Độ dài và cấu trúc dùng thử

Thử thời lượng hoặc quyền truy cập nếu có bằng chứng người dùng cần thêm thời gian hay một bối cảnh cụ thể để đánh giá. Cân bằng khả năng đạt giá trị với độ trễ doanh thu và chi phí phục vụ. Một thử nghiệm kéo dài thời gian thử cần đủ thời gian đọc kết quả, không thể đánh giá như thay màu nút.

### Gói, giá và ưu đãi

Ghi rõ thay đổi nằm ở giá thực trả, chu kỳ thanh toán, quyền lợi hay mức sử dụng. Giữ lời chào nhất quán cho khách đã nhận, minh bạch tổng tiền và thời hạn ưu đãi. Khi thay nhiều thành phần, chỉ kết luận về cả gói can thiệp. Theo dõi khả năng khách chỉ mua khi có ưu đãi và sự dịch chuyển từ gói khác, thay vì chỉ nhìn doanh thu gói được quảng bá.

### Trải nghiệm thanh toán

Thử giảm bước không cần thiết hoặc làm rõ lỗi có thể sửa được. Không “tối ưu” bằng cách che phụ phí, giấu chu kỳ gia hạn, đánh dấu sẵn lựa chọn gây bất ngờ hoặc làm việc hủy khó hơn việc mua. Những cách đó có thể tạo giao dịch nhưng làm suy giảm chất lượng tăng trưởng.

## 11. Đọc kết quả khi dữ liệu không cho câu trả lời đơn giản

### Không có ý nghĩa thống kê

Có thể là tác động nhỏ, dữ liệu còn nhiễu hoặc thiết kế chưa đủ độ nhạy. Đọc khoảng tin cậy để biết còn những mức tăng và giảm nào chưa loại trừ được. “Chưa đủ bằng chứng” khác với “hai phương án tương đương”. Muốn kết luận tương đương hoặc không thua kém phải có biên và thiết kế phù hợp.

### Chỉ một phân khúc thắng

Phân khúc được định nghĩa trước, như người mua cá nhân và người mua cho nhóm, giúp kiểm tra giả thuyết rõ hơn. Nếu sau khi xem dữ liệu mới thử hàng chục cách chia và chọn ô đẹp nhất, kết quả nên được coi là khám phá. Cần kiểm tra khác biệt tác động giữa các phân khúc và xác nhận, không chỉ vì một nhóm có p-value nhỏ còn nhóm kia thì không.

### Nhiều chỉ số cùng thay đổi

Một chỉ số chính tránh việc tùy ý chọn kết quả có lợi. Nếu có nhiều giả thuyết quyết định hoặc nhiều nhánh, cần quy tắc xử lý kiểm định nhiều lần. Chỉ số chẩn đoán dùng để giải thích và tạo giả thuyết tiếp theo, không tự động trở thành tiêu chí thắng sau khi đã biết kết quả.

### Ngắn hạn tốt, dài hạn chưa rõ

Có thể triển khai từng bước chỉ khi quy tắc rủi ro cho phép, với cơ chế quay lui và theo dõi cohort lâu hơn. Nêu rõ phần đã biết, phần chưa trưởng thành và điều kiện phải dừng. Không chuyển một kết quả ngắn hạn thành cam kết doanh thu năm hoặc khẳng định giữ chân lâu dài.

### Không thể ngẫu nhiên hóa

Phỏng vấn về mức sẵn lòng trả, thử thông điệp và phân tích trước–sau giúp học nhanh nhưng có giới hạn. Mùa vụ, nguồn khách và chiến dịch khác có thể làm thay đổi chuyển đổi. Nếu dùng thiết kế bán thực nghiệm, cần nêu giả định và kiểm tra tương ứng; không gọi so sánh tháng này với tháng trước là A/B ngẫu nhiên.

## 12. Từ kết quả thử nghiệm đến lộ trình tăng trưởng

Một báo cáo hữu ích trả lời ngắn gọn: đã thử giả thuyết nào, trên ai, dữ liệu có đáng tin không, tác động và độ bất định ra sao, đánh đổi nào xuất hiện, quyết định tiếp theo là gì.

Sau quyết định, đưa việc cần làm vào lộ trình có chủ đích:

- **Khi có thể triển khai:** mở rộng có kiểm soát, kiểm tra sự nhất quán của đề nghị, theo dõi hoàn tiền và kết quả sau mua ở quy mô lớn hơn.
- **Khi cần sửa:** nêu cơ chế có khả năng sai, bằng chứng cần bổ sung và thử nghiệm tiếp theo nhỏ nhất có thể phân biệt các cách giải thích.
- **Khi nên dừng hướng thử:** ghi lại nhóm người dùng, điều kiện và mức tác động đã loại trừ để tránh thử lại cùng ý tưởng chỉ với hình thức khác.

Bài học cốt lõi là tối ưu quyết định mua sau khi người dùng hiểu và nhận được giá trị. Chuyển đổi đáng theo đuổi là chuyển đổi tạo ra khách hàng phù hợp và đóng góp bền vững, chứ không chỉ một bước nhảy ngắn hạn trên biểu đồ thanh toán.

## Lỗi thường gặp và cách sửa

| Biểu hiện hoặc cách làm sai | Nguyên nhân và hệ quả thực tế | Cách sửa cụ thể |
|---|---|---|
| Chỉ chia người mua cho người đã xem đề nghị | Biến thể có thể thay đổi chính nhóm người xem; hai mẫu số không còn đại diện cùng quần thể | Dùng toàn bộ đơn vị được phân nhóm cho chỉ số chính; giữ tỷ lệ theo lượt xem làm chẩn đoán |
| Phân nhóm từng thành viên dù thanh toán theo workspace | Đồng nghiệp thấy lời chào khác nhau và ảnh hưởng lẫn nhau; phóng đại số quan sát độc lập | Gán ổn định ở cấp workspace; nếu dùng chung người mua giữa các workspace, xử lý ở cấp cụm phù hợp |
| Đọc nhánh dùng thử dài khi chưa hết cửa sổ chung | Nhầm độ trễ quyết định mua với giảm khả năng chuyển đổi | Chốt cùng mốc phân nhóm và chân trời đo; chờ từng đơn vị đủ thời gian thay vì so hai nhánh ở các mốc sau hết thử khác nhau |
| Dừng khi p-value lần đầu thấp hơn ngưỡng | Chọn thời điểm đẹp qua nhiều lần nhìn làm tăng rủi ro kết luận sai | Tuân thủ cỡ mẫu và quy tắc dừng đã chọn; nếu cần đọc liên tục, thiết kế phương pháp tuần tự từ đầu |
| Cộng mỗi thông báo thanh toán như một giao dịch mới | Gửi lại thông báo tạo doanh thu và chuyển đổi giả | Khử trùng theo mã giao dịch; chuyển đổi đếm workspace duy nhất; đối soát nguồn thanh toán phía máy chủ |
| Tuyên bố B thắng vì chuyển đổi tăng, bỏ qua hoàn tiền | Giao dịch tăng nhưng kỳ vọng sai hoặc đóng góp xấu đi; khách mua rồi hối tiếc | Áp dụng bảng quyết định đã chốt: tăng chuyển đổi nhưng vượt biên bảo vệ thì không mở rộng; điều tra và thử lại |
| Coi chỉ số bảo vệ không có ý nghĩa thống kê là an toàn | Mẫu nhỏ có thể chưa phát hiện mức hại đáng lo; không bác bỏ không đồng nghĩa tương đương | Đặt biên chấp nhận, thiết kế độ nhạy và kiểm tra giới hạn khoảng tin cậy theo biên trước khi phê duyệt |

## Bài thực hành

Bốn bài độc lập, sắp từ tính toán cơ bản đến thiết kế tổng hợp. Mọi số liệu là giả lập; không cộng dồn các tình huống với nhau hoặc với sản phẩm mẫu.

### Bài 1 — Chọn đúng mẫu số

**Đầu vào:** Hai nhánh được phân nhóm ngẫu nhiên có 1.000 tài khoản độc lập mỗi nhánh và đều đủ 28 ngày quan sát. A có 400 tài khoản xem đề nghị và 80 tài khoản thanh toán; B có 800 tài khoản xem đề nghị và 100 tài khoản thanh toán. Mọi người mua trong bài đều đã xem đề nghị. Chưa có kết quả bảo vệ hoặc độ bất định.

**Đầu ra:** Tính chuyển đổi trên mẫu được phân nhóm và trên người xem đề nghị cho từng nhánh; tính chênh lệch điểm phần trăm và mức tăng tương đối của chỉ số chính. Viết hai câu kết luận, phân biệt cải thiện quan sát với đủ bằng chứng triển khai.

### Bài 2 — Xử lý giao dịch gửi lại và hoàn tiền muộn

**Đầu vào:** Một workspace được gán B tại mốc 0, mở thanh toán hai lần nhưng chỉ có một `payment_id` thành công 300.000 đồng vào ngày 10. Ngày 11 hệ thống gửi lại thông báo của chính giao dịch đó; ngày 45 phát sinh một khoản hoàn tiền một phần 100.000 đồng. Workspace đã được theo dõi đủ 60 ngày. Chỉ số chính là thanh toán trong 28 ngày, bảo vệ là có khoản hoàn tiền trong 60 ngày; chưa cho chi phí phục vụ.

**Đầu ra:** Ghi số giao dịch thành công duy nhất, số workspace chuyển đổi, số workspace có hoàn tiền, tiền thu trừ hoàn tiền trong 60 ngày. Viết quy tắc xử lý gửi lại và giải thích vì sao chưa gọi số tiền tính được là đóng góp hoặc tác động của B.

### Bài 3 — Xác định khi nào dữ liệu trưởng thành

**Đầu vào:** Một thử nghiệm nhận mẫu từ mốc lịch chung T=0 đến T=30. A dùng thử 14 ngày, B dùng thử 21 ngày. Chỉ số chính đo trong 35 ngày và bảo vệ hoàn tiền đo trong 60 ngày, đều từ lúc từng tài khoản được phân nhóm. Tại T=45, nhóm muốn ra quyết định đầy đủ. Bỏ qua độ trễ nạp dữ liệu khi tính mốc thời gian.

**Đầu ra:** Tính số ngày quan sát của tài khoản vào cuối cùng, mốc sớm nhất có thể đọc toàn bộ chỉ số chính và mốc sớm nhất có thể đọc toàn bộ chỉ số bảo vệ. Nêu cách xử lý báo cáo tại T=45 mà không loại tùy ý tài khoản vào muộn và một ngoại lệ phải dừng ngay.

### Bài 4 — Thiết kế thử nghiệm thời gian dùng thử

**Đầu vào:** Một công cụ lập kế hoạch cá nhân cho dùng thử không yêu cầu thẻ. Người dùng phải chủ động thanh toán sau khi trải nghiệm. Dùng thử hiện tại kéo dài 14 ngày. Trong 2.000 tài khoản thuộc một cohort lịch sử đã có đủ thời gian quan sát, 160 tài khoản thanh toán trong 35 ngày từ lúc bắt đầu thử. Phỏng vấn gợi ý một số người cần hoàn thành một chu kỳ công việc dài hơn mới đánh giá được lợi ích.

Nhóm đề xuất thử 21 ngày thay vì 14 ngày. Giá và quyền lợi trả phí giữ nguyên. Đây mới là giả thuyết, chưa có số liệu kết quả cho hai nhánh. Giả định tài khoản là đơn vị mua độc lập; người đã mua và tài khoản thử nội bộ không thuộc quần thể.

**Đầu ra:** Viết bản thiết kế với đủ bảy thành phần:

1. Giả thuyết có cơ chế tác động, không chỉ nêu mong muốn tăng chuyển đổi.
2. Điều kiện tham gia, mốc phân nhóm và mẫu số của chỉ số chính.
3. Cửa sổ đo để hai nhánh có cùng thời gian quan sát từ lúc phân nhóm.
4. Một chỉ số chẩn đoán và ít nhất ba chỉ số bảo vệ, bao gồm một chỉ số về chi phí hoặc kinh tế.
5. Giải thích tại sao không thể so sánh ngay số người trả phí tại ngày 15 rồi tuyên bố nhánh 21 ngày thất bại.
6. Dữ liệu còn thiếu để tính cỡ mẫu và thời điểm có thể đọc kết quả cuối cùng.
7. Quy tắc quyết định cho ba trường hợp: chuyển đổi tăng nhưng chi phí tăng mạnh; kết quả chưa đủ rõ; có sự cố thu tiền hoặc sai điều kiện trải nghiệm.

<details>
<summary>Đáp án gợi ý cho Bài 1–4</summary>

**Bài 1.** Chỉ số chính: A = 80/1.000 = 8%; B = 100/1.000 = 10%; tăng 2 điểm phần trăm, tương đương 25% tương đối. Theo người xem: A = 80/400 = 20%; B = 100/800 = 12,5%. B tăng chuyển đổi quan sát trên quần thể được phân nhóm dù tỷ lệ trên người xem giảm; mẫu số người xem chịu tác động của biến thể nên không thay thế chỉ số chính. Chưa đủ dữ liệu về độ bất định, chất lượng đo, kinh tế và bảo vệ để phê duyệt triển khai.

**Bài 2.** Có 1 giao dịch thành công duy nhất, 1 workspace chuyển đổi và 1 workspace có hoàn tiền. Tiền thu trừ hoàn tiền = 300.000 − 100.000 = 200.000 đồng; chưa trừ chi phí nên chưa phải đóng góp. Hai lần mở thanh toán không phải hai lần mua; thông báo gửi lại không tạo giao dịch mới. Dùng `payment_id` làm khóa giao dịch, mã khoản hoàn tiền riêng để khử trùng hoàn tiền và liên kết về giao dịch gốc; khi hoàn một phần, vẫn giữ chuyển đổi trong 28 ngày nhưng ghi bảo vệ và điều chỉnh tiền trong 60 ngày đúng một lần. Một workspace không có đối chứng không thể chứng minh tác động của B.

**Bài 3.** Tài khoản cuối có 45 − 30 = 15 ngày quan sát. Toàn bộ chỉ số chính sớm nhất trưởng thành tại T=30+35=65; toàn bộ bảo vệ sớm nhất tại T=30+60=90. Các mốc này chưa bao gồm độ trễ dữ liệu, kiểm tra chất lượng hoặc yêu cầu cỡ mẫu. Tại T=45, đánh dấu kết quả là tạm thời; có thể trình bày riêng cohort vào sớm đã trưởng thành theo quy tắc định trước, không coi cohort đó là toàn bộ mẫu và không loại tài khoản vào muộn khỏi phân tích cuối. Dừng ngay khi có thu tiền sai điều kiện hoặc mất khả năng hủy; không chờ T=90 để xử lý an toàn.

**Bài 4.** Một thiết kế hợp lý, đánh số theo bảy yêu cầu:

1. Với tài khoản mới đủ điều kiện bắt đầu thử, kéo thời gian từ 14 lên 21 ngày có thể tăng xác suất thanh toán trong 35 ngày vì họ có thời gian hoàn thành một chu kỳ công việc và thấy giá trị; giữ nguyên giá và quyền lợi. Đây là giả thuyết cần kiểm chứng, không phải kết quả đã biết.
2. Chọn tài khoản mới, chưa mua và không phải tài khoản nội bộ; phân ngẫu nhiên A/B khi đủ điều kiện bắt đầu dùng thử, trước khi áp dụng thời lượng khác nhau. Mẫu số là toàn bộ tài khoản hợp lệ được phân nhóm, giữ nhánh ban đầu dù không dùng hoặc không mua.
3. Có thể dùng Conversion_35d tính từ mốc phân nhóm cho cả hai nhánh. Phải kiểm tra 35 ngày có đủ cho chu kỳ mua thực tế hay không trước khi chạy; không thay cửa sổ vì đã thấy kết quả bất lợi.
4. Chẩn đoán: tỷ lệ hoàn thành một chu kỳ công việc tạo giá trị. Bảo vệ: chi phí phục vụ trên tài khoản được phân nhóm trong cửa sổ cố định; xác suất hoàn tiền đến mốc dài hơn đã chọn; lỗi hoặc yêu cầu hỗ trợ; có thể bổ sung còn trả phí và hoạt động tại mốc chung. Mỗi chỉ số cần định nghĩa và biên chấp nhận riêng trước khi chạy, không mượn mặc định biên của ví dụ workspace.
5. Tại ngày 15, nhiều người ở nhánh 21 ngày chưa đến hạn quyết định mua. Khác biệt có thể phản ánh độ trễ; nó không trả lời xác suất chuyển đổi tại ngày 35.
6. Tỷ lệ lịch sử 160/2.000 = 8% chỉ hỗ trợ lập kế hoạch, không thay đối chứng đồng thời. Cần mức tác động muốn phát hiện, sai lầm loại I, lực kiểm định, lưu lượng đủ điều kiện, độ biến thiên kinh tế và thiết kế đủ độ nhạy cho bảo vệ. Sau khi kết thúc nhận mẫu, chờ tài khoản cuối hoàn tất cả cửa sổ chính lẫn cửa sổ bảo vệ, cộng độ trễ đã quy định; không thể tính cỡ mẫu hay ngày lịch cụ thể chỉ từ 8%.
7. Nếu chuyển đổi tăng nhưng kinh tế hoặc chi phí vượt biên đã duyệt, không mở rộng và điều tra đánh đổi. Nếu kết quả chưa rõ khi đạt điểm kết thúc, báo chưa đủ bằng chứng, giữ A và thiết kế vòng sau nếu đáng làm; không kéo dài tùy ý để tìm ý nghĩa thống kê. Nếu có thu tiền hoặc điều kiện trải nghiệm sai, dừng can thiệp lỗi, khôi phục trải nghiệm an toàn và đánh giá tính hợp lệ của dữ liệu trước khi dùng lại; không gom thêm thanh toán để làm đẹp kết quả.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao “bắt đầu thanh toán” không đủ để gọi là chuyển đổi trả phí?
2. Vì sao tỷ lệ hoàn tiền trên người đã mua hữu ích cho vận hành nhưng không tự chứng minh tác động nhân quả lên cùng một nhóm khách?
3. Phát hiện lệch tỷ lệ phân bổ mẫu bất thường trước khi đọc tác động có ý nghĩa gì? Có nên xóa bớt nhánh đông hơn không?
4. Khoảng tin cậy tăng chuyển đổi [0,26; 2,74] điểm phần trăm có chứng minh tác động tối thiểu 1 điểm phần trăm không? Vì sao?
5. Vì sao không thể gọi hai phương án tương đương chỉ vì khác biệt chưa có ý nghĩa thống kê?
6. Nếu cùng lúc thay giá, quyền lợi và thông điệp, kết luận nào còn hợp lệ và kết luận nào không?

<details>
<summary>Đáp án gợi ý cho Câu hỏi 1–6</summary>

1. Người dùng có thể bỏ dở, bị từ chối hoặc đang chờ xác thực. Chỉ ghi chuyển đổi khi sự kiện thanh toán thành công đáp ứng định nghĩa đã chốt và có nguồn ghi nhận đáng tin.
2. Việc mua xảy ra sau can thiệp; B có thể làm nhóm người mua khác thành phần so với A. Tỷ lệ có điều kiện giúp xử lý vận hành, còn chỉ số hoàn tiền trên toàn bộ mẫu giữ được quần thể được phân nhóm để đánh giá tác động chính sách.
3. Đó là cảnh báo có thể có lỗi phân nhóm, ghi nhận hoặc lọc dữ liệu, khiến so sánh không đáng tin. Điều tra nguyên nhân trước; xóa bớt quan sát để ép 50/50 có thể che lỗi và tạo sai lệch mới.
4. Không. Khoảng còn bao gồm những mức tăng nhỏ hơn 1 điểm phần trăm; nó hỗ trợ mức tăng dương theo phương pháp minh họa, không chứng minh toàn bộ tác động khả dĩ đều lớn hơn 1.
5. Thử nghiệm có thể thiếu độ nhạy và khoảng tin cậy còn chứa cả tăng lẫn giảm đáng kể. Tương đương hoặc không thua kém cần biên và thiết kế tương ứng, không phải chỉ không bác bỏ được khác biệt bằng 0.
6. Có thể kết luận về tác động của cả gói can thiệp nếu thiết kế hợp lệ. Không tách riêng đóng góp của thông điệp, giá hoặc quyền lợi nếu thiết kế không cho phép nhận diện các tác động đó.

</details>

## Checklist nghiệm thu

- [ ] Ghi rõ mô hình miễn phí hoặc dùng thử, điều kiện trả tiền, giá và quyền lợi mà người dùng sẽ thấy.
- [ ] Giả thuyết nêu đủ quần thể, can thiệp, cơ chế, kết quả và cửa sổ đo.
- [ ] Quy tắc đủ điều kiện và loại trừ được cố định trước can thiệp, không thay theo kết quả.
- [ ] Đơn vị phân nhóm phù hợp cấp mua; kiểm tra nhánh ổn định qua thiết bị và thành viên, xử lý nguy cơ chung người mua.
- [ ] Chỉ số chính đếm đơn vị duy nhất trên toàn bộ mẫu được phân nhóm; chẩn đoán không lén thay mẫu số chính.
- [ ] Cỡ mẫu, mức tác động thiết kế, cách suy luận và quy tắc dừng được chốt; không dừng vì vừa thấy số đẹp.
- [ ] Phân biệt ngừng nhận mẫu với hoàn tất cửa sổ quan sát; báo cáo chỉ rõ cohort nào chưa trưởng thành.
- [ ] Đã thử thanh toán thành công, lỗi, gửi lại thông báo, hoàn tiền một phần và hoàn tiền sau cửa sổ chuyển đổi.
- [ ] Đối soát chất lượng đo và lệch phân bổ mẫu; không chứa dữ liệu thẻ hoặc nội dung riêng tư không cần thiết trong sự kiện.
- [ ] Biên bảo vệ, cửa sổ sau mua và cách đánh giá độ bất định đủ rõ để kiểm tra đạt hoặc không đạt.
- [ ] Đóng góp dùng cùng quần thể và cửa sổ; không trừ hoàn tiền hai lần hoặc coi tổng tiền là đủ để tính độ bất định.
- [ ] Bản ghi quyết định có người phụ trách, việc tiếp theo và điều kiện dừng hoặc quay lui khi thu tiền hay điều kiện trải nghiệm sai.

## Tài liệu tham khảo

1. [Microsoft Research — Patterns of Trustworthy Experimentation: During-Experiment Stage](https://www.microsoft.com/en-us/research/articles/patterns-of-trustworthy-experimentation-during-experiment-stage/)
   Tra cứu vai trò chỉ số chất lượng dữ liệu, chỉ số bảo vệ và việc đọc kết quả trong khi thử nghiệm; dùng khi lập quy tắc theo dõi chuyển đổi.
2. [Microsoft Research — Diagnosing Sample Ratio Mismatch in A/B Testing](https://www.microsoft.com/en-us/research/articles/diagnosing-sample-ratio-mismatch-in-a-b-testing/)
   Tra cứu chẩn đoán lệch tỷ lệ phân bổ mẫu trước khi tin tác động của biến thể nâng cấp hoặc dùng thử.
3. [NIST Dataplot — Difference of Proportions Confidence Limits](https://itl.nist.gov/div898/software/dataplot/refman1/auxillar/diffprop.htm)
   Tra cứu khoảng tin cậy cho chênh lệch hai tỷ lệ; hỗ trợ đọc độ bất định của tỷ lệ chuyển đổi thay vì chỉ nhìn mức tăng điểm.
