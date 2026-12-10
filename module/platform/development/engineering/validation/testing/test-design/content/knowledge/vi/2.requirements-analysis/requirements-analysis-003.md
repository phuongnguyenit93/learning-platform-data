# Nhận diện quy tắc nghiệp vụ, ràng buộc và giả định

Phân tích yêu cầu là bước nền tảng của **VALIDATION_TESTING_TEST_DESIGN**. Công việc của bước này là biến yêu cầu và quy tắc nghiệp vụ thành test case có đầu vào, kết quả mong đợi và khả năng truy vết rõ ràng. Trước khi chọn kỹ thuật phân lớp tương đương, giá trị biên, bảng quyết định, chuyển trạng thái hay kiểm thử theo rủi ro, người thiết kế kiểm thử cần hiểu chính xác hệ thống phải quyết định điều gì, trong điều kiện nào và theo giới hạn nào.

Chương **Phân tích yêu cầu** tập trung vào việc nhận diện ba loại thông tin thường đan xen trong tài liệu: quy tắc nghiệp vụ, ràng buộc và giả định. Nếu nhầm lẫn chúng, nhóm có thể bỏ sót trường hợp ngoại lệ, biến một suy đoán thành tiêu chí nghiệm thu hoặc viết test case không có căn cứ.

Sau bài học, người học có thể:

- Tách quy tắc nghiệp vụ, ràng buộc và giả định khỏi mô tả yêu cầu.
- Xác định điều kiện, dữ liệu đầu vào, kết quả, ngoại lệ và thứ tự ưu tiên của một quy tắc.
- Ghi nhận điểm mơ hồ, mâu thuẫn và câu hỏi cần xác nhận.
- Liên kết từng quy tắc với nguồn yêu cầu và các test case tương ứng.

## 1. Phân biệt quy tắc nghiệp vụ, ràng buộc và giả định

Ba khái niệm này có liên quan nhưng trả lời những câu hỏi khác nhau.

| Loại thông tin | Câu hỏi cần trả lời | Ví dụ |
|---|---|---|
| Quy tắc nghiệp vụ | Hệ thống phải đưa ra quyết định hoặc xử lý nào khi điều kiện xảy ra? | Thành viên hạng Gold được giảm 10% giá trị hàng hóa, tối đa 100.000 đồng. |
| Ràng buộc | Hành vi, dữ liệu hoặc quy trình bị giới hạn bởi điều kiện nào? | Một đơn hàng chỉ được áp dụng tối đa một mã khuyến mãi. |
| Giả định | Nhóm đang tạm coi điều gì là đúng dù chưa có nguồn xác nhận? | Nhóm tạm giả định hạng thành viên được xác định tại thời điểm thanh toán. |

### Quy tắc nghiệp vụ

Quy tắc nghiệp vụ thể hiện chính sách, quyết định hoặc cách vận hành của tổ chức. Quy tắc thường có thể diễn đạt thành cấu trúc:

**Khi** điều kiện A thỏa mãn, **thì** hệ thống thực hiện hành động B và tạo ra kết quả C; nếu có ngoại lệ D thì áp dụng cách xử lý E.

Một quy tắc tốt cần xác định được:

- Chủ thể hoặc đối tượng chịu tác động.
- Điều kiện kích hoạt và dữ liệu dùng để đánh giá điều kiện.
- Hành động hoặc kết quả phải có.
- Ngoại lệ, thứ tự ưu tiên và cách xử lý khi điều kiện không thỏa mãn.

Ví dụ: “Khi khách hàng có hạng Gold, hệ thống giảm 10% giá trị hàng hóa trong đơn, nhưng số tiền giảm không vượt quá 100.000 đồng.” Câu này chứa điều kiện là hạng Gold, cơ sở tính là giá trị hàng hóa và giới hạn là mức giảm tối đa.

### Ràng buộc

Ràng buộc đặt giới hạn hoặc điều kiện bắt buộc lên dữ liệu, người dùng, thời gian, quy trình hay tích hợp. Một số nhóm thường gặp:

- **Miền giá trị:** số lượng phải là số nguyên dương; ngày kết thúc không được trước ngày bắt đầu.
- **Giới hạn:** số tiền tối đa, số lần thử, dung lượng tệp hoặc số bản ghi mỗi yêu cầu.
- **Điều kiện vai trò:** chỉ người có quyền phù hợp mới được phê duyệt hoặc xem dữ liệu.
- **Trình tự:** đơn hàng phải được xác nhận trước khi giao; không thể hoàn tiền cho giao dịch chưa thanh toán.
- **Thời gian:** yêu cầu phải được gửi trước hạn chót; thời điểm được tính theo múi giờ đã quy định.
- **Tương tác dữ liệu:** tổng phân bổ không được vượt ngân sách; mã sản phẩm phải tồn tại trước khi tạo dòng đơn hàng.

Ràng buộc có thể xuất phát từ chính sách nghiệp vụ, hợp đồng, quy định pháp lý hoặc giới hạn kỹ thuật. Khi ghi nhận, cần lưu nguồn và phạm vi áp dụng để tránh coi một giới hạn của hệ thống hiện tại là chính sách nghiệp vụ lâu dài.

### Giả định

Giả định là điều nhóm tạm chấp nhận để tiếp tục phân tích hoặc thiết kế trong khi chưa có đủ bằng chứng. Giả định không tự động trở thành yêu cầu đã được phê duyệt.

Ví dụ: tài liệu nói “đơn được xử lý trong ngày” nhưng không chỉ rõ ngày làm việc hay ngày dương lịch, cũng không nêu múi giờ. Nếu nhóm tự chọn ngày làm việc theo giờ địa phương mà không ghi nhận, các test case sẽ phản ánh suy đoán của nhóm.

Mỗi giả định cần có nội dung cụ thể, lý do, người chịu trách nhiệm xác nhận, ảnh hưởng nếu giả định sai và trạng thái xác nhận. Khi giả định được xác nhận, cập nhật lại thành yêu cầu hoặc ràng buộc có nguồn. Khi bị bác bỏ, đánh giá lại các test case chịu ảnh hưởng.

## 2. Tìm nguồn và giữ dấu vết của yêu cầu

Quy tắc có thể nằm rải rác trong nhiều nguồn:

- Tài liệu yêu cầu, user story và tiêu chí chấp nhận.
- Quy trình nghiệp vụ, sơ đồ luồng và chính sách vận hành.
- Hợp đồng API, đặc tả tích hợp và mô hình dữ liệu.
- Quy định, điều khoản dịch vụ và tài liệu tuân thủ.
- Biên bản trao đổi với chủ sản phẩm, chuyên gia nghiệp vụ hoặc người vận hành.
- Hành vi của hệ thống hiện tại và dữ liệu thực tế, khi chúng được dùng làm bằng chứng để làm rõ yêu cầu.

Không nên chỉ dựa vào tên màn hình hoặc hành vi đang có của phần mềm để kết luận chính sách mong muốn. Hành vi hiện tại có thể là lỗi hoặc di sản chưa được phê duyệt. Nếu hai nguồn khác nhau, ghi nhận cả hai và yêu cầu người có thẩm quyền xác định nguồn hoặc phiên bản được áp dụng.

Với mỗi thông tin được trích xuất, lưu tối thiểu:

| Trường | Nội dung cần lưu |
|---|---|
| ID | Mã duy nhất, chẳng hạn BR-01, CON-01 hoặc ASM-01. |
| Nội dung gốc | Câu chữ nguyên bản hoặc đoạn trích đủ ngữ cảnh. |
| Diễn giải kiểm thử | Phát biểu ngắn, nguyên tử và có thể kiểm chứng. |
| Nguồn | Tên tài liệu, mã yêu cầu, liên kết, mục hoặc biên bản liên quan. |
| Phiên bản | Phiên bản tài liệu hoặc ngày quyết định. |
| Chủ sở hữu | Người hoặc vai trò có quyền xác nhận quy tắc. |
| Trạng thái | Đã xác nhận, cần làm rõ, đang giả định, bị thay thế hoặc hết hiệu lực. |

ID ổn định giúp liên kết quy tắc với test case, kết quả thực thi và lỗi. Khi yêu cầu thay đổi, nhóm có thể tìm được những kiểm thử cần xem xét lại.

## 3. Quy trình nhận diện và phân rã quy tắc

### Bước 1: Đọc yêu cầu trong ngữ cảnh nghiệp vụ

Trước khi tách câu, xác định mục tiêu quy trình, người tham gia, đối tượng dữ liệu và điểm bắt đầu/kết thúc. Một câu như “xác nhận đơn hợp lệ” không đủ rõ nếu chưa biết ai xác nhận, đơn ở trạng thái nào và “hợp lệ” được đánh giá theo tiêu chí nào.

Đọc cả phần trước và sau câu yêu cầu để nhận ra thuật ngữ được định nghĩa ở nơi khác, điều kiện phụ thuộc và ngoại lệ. Ghi lại từ ngữ chưa được định nghĩa thay vì tự diễn giải.

### Bước 2: Chia yêu cầu thành các phát biểu nguyên tử

Một câu có nhiều điều kiện hoặc kết quả nên được tách thành các quy tắc nhỏ có thể kiểm chứng độc lập. Giữ liên kết tới câu nguồn để không làm mất ngữ cảnh.

Ví dụ, câu “Khách hàng Gold được giảm 10%, tối đa 100.000 đồng, không áp dụng cho phí vận chuyển” có thể tách thành:

1. Khách hàng Gold được giảm 10% trên giá trị hàng hóa.
2. Số tiền giảm tối đa là 100.000 đồng.
3. Phí vận chuyển không nằm trong cơ sở tính giảm giá.

Việc tách giúp mỗi quy tắc có thể được kiểm thử riêng, đồng thời vẫn có thể kiểm tra kết hợp khi các quy tắc cùng ảnh hưởng một kết quả.

### Bước 3: Xác định điều kiện và kết quả

Với mỗi quy tắc, tìm các thành phần sau:

- **Đầu vào:** trường dữ liệu, giá trị, vai trò, trạng thái hoặc sự kiện liên quan.
- **Điều kiện:** phép so sánh, điều kiện kết hợp, điều kiện loại trừ và điều kiện thời gian.
- **Kết quả:** giá trị trả về, trạng thái mới, hành động được phép hoặc thông báo lỗi.
- **Ngoại lệ:** dữ liệu thiếu, không hợp lệ, trùng lặp, hết hạn hoặc phụ thuộc không sẵn sàng.
- **Ưu tiên:** quy tắc nào thắng khi nhiều quy tắc cùng áp dụng.

Chú ý các từ chỉ biên và logic như “ít nhất”, “nhiều hơn”, “không vượt quá”, “trước”, “sau”, “và”, “hoặc”, “trừ khi”. Chẳng hạn, “không vượt quá 100.000” bao gồm giá trị đúng bằng 100.000; “nhỏ hơn 100.000” thì không.

### Bước 4: Tìm giới hạn và miền dữ liệu

Xác định kiểu dữ liệu, miền hợp lệ, giá trị nhỏ nhất/lớn nhất, đơn vị đo, độ chính xác, định dạng, khả năng bỏ trống và giá trị mặc định. Với ngày giờ, cần làm rõ múi giờ, thời điểm bắt đầu/kết thúc và cách xử lý thời điểm đúng tại ranh giới.

Ngoài từng trường riêng lẻ, hãy xem xét quan hệ giữa các trường. Ví dụ, ngày giao hàng phải sau ngày đặt hàng; số lượng được duyệt không thể lớn hơn số lượng yêu cầu; tổng các khoản phân bổ phải bằng tổng ngân sách.

### Bước 5: Tìm ngoại lệ và tương tác giữa các quy tắc

Đặt câu hỏi về các trường hợp không đi theo luồng thông thường:

- Điều gì xảy ra khi thiếu dữ liệu hoặc dữ liệu không hợp lệ?
- Có trường hợp miễn trừ theo vai trò, loại khách hàng, khu vực hoặc thời gian không?
- Nếu hai quy tắc cùng áp dụng nhưng cho kết quả khác nhau, quy tắc nào được ưu tiên?
- Nếu một thao tác được gửi lại, xử lý trùng lặp như thế nào?
- Nếu trạng thái thay đổi trong lúc xử lý, hệ thống dùng trạng thái tại thời điểm nào?

Không suy ra hành vi lỗi chỉ từ câu mô tả luồng thành công. Hãy ghi thành câu hỏi nếu tài liệu chưa quy định cách xử lý.

### Bước 6: Gắn nhãn điều chưa chắc chắn và xác nhận

Phân loại từng điểm chưa rõ thành câu hỏi, mâu thuẫn hoặc giả định. Gửi câu hỏi có ngữ cảnh cụ thể: trích dẫn yêu cầu, mô tả tình huống, các cách hiểu có thể có và ảnh hưởng tới kiểm thử. Lưu câu trả lời cùng người xác nhận và phiên bản nguồn.

### Bước 7: Kiểm tra tính đầy đủ và truy vết

Đảm bảo mỗi quy tắc có nguồn, điều kiện, kết quả và trạng thái rõ ràng. Đảm bảo các câu hỏi chưa giải quyết có người phụ trách. Khi chuyển sang thiết kế test case, mỗi quy tắc quan trọng phải có kiểm thử tương ứng hoặc lý do rõ ràng vì sao chưa thể kiểm thử.

## 4. Ví dụ: phân tích chính sách giảm giá đơn hàng

Giả sử nhóm nhận được một bộ quy tắc minh họa cho cửa hàng trực tuyến:

- Khách hàng hạng Gold được giảm 10% giá trị hàng hóa, tối đa 100.000 đồng; khách hàng hạng khác không có mức giảm thành viên này.
- Phí vận chuyển không nằm trong giá trị dùng để tính mức giảm.
- Mỗi đơn hàng chỉ được áp dụng một mã khuyến mãi. Nếu người dùng nhập mã thứ hai, hệ thống từ chối mã mới và giữ mã đã được áp dụng trước đó.

Đây là ví dụ phục vụ thực hành, không đại diện cho chính sách của một tổ chức cụ thể.

### Danh mục quy tắc

| ID | Phân loại | Phát biểu có thể kiểm chứng | Dữ liệu liên quan |
|---|---|---|---|
| BR-01 | Quy tắc nghiệp vụ | Hạng Gold được giảm 10% giá trị hàng hóa, giới hạn tối đa 100.000 đồng; hạng khác không nhận mức giảm thành viên này. | Hạng thành viên, giá trị hàng hóa |
| BR-02 | Quy tắc nghiệp vụ | Phí vận chuyển không được cộng vào cơ sở tính giảm giá. | Phí vận chuyển, cơ sở tính giảm |
| BR-03 | Quy tắc nghiệp vụ | Đơn hàng chỉ giữ một mã khuyến mãi; thao tác nhập mã thứ hai bị từ chối và mã đầu tiên vẫn được giữ. | Danh sách mã, trạng thái áp dụng mã |
| CON-01 | Ràng buộc | Số tiền giảm theo chính sách thành viên không vượt quá 100.000 đồng. | Số tiền giảm |
| ASM-01 | Giả định cần xác nhận | Chưa có quy định về cách làm tròn khi 10% giá trị hàng hóa tạo ra phần thập phân của một đồng. | Giá trị hàng hóa, số tiền giảm |

Trong ví dụ này, BR-01 và CON-01 có liên hệ: giới hạn tối đa là một phần của quy tắc tính giảm, đồng thời cũng là ràng buộc trên kết quả. Có thể quản lý giới hạn như một thuộc tính của BR-01 nếu công cụ quản lý yêu cầu không bắt buộc tách riêng. Điều quan trọng là giới hạn phải được truy vết và kiểm thử.

### Chuyển quy tắc thành điều kiện kiểm thử

Với BR-01, có thể biểu diễn phép tính trước khi làm rõ quy tắc làm tròn:

~~~text
Nếu hạng thành viên = Gold:
    mức giảm thô = giá trị hàng hóa × 10%
    mức giảm áp dụng = giá trị nhỏ hơn giữa mức giảm thô và 100.000 đồng
Nếu hạng thành viên khác:
    mức giảm thành viên = 0 đồng
~~~

BR-02 xác định phí vận chuyển không tham gia phép tính. Vì vậy, khi phí vận chuyển thay đổi nhưng hạng thành viên và giá trị hàng hóa giữ nguyên, mức giảm thành viên phải giữ nguyên. Tổng tiền phải thanh toán vẫn có thể thay đổi do phí vận chuyển.

### Test case minh họa và liên kết truy vết

| Test ID | Đầu vào chính | Kết quả mong đợi | Truy vết |
|---|---|---|---|
| TC-01 | Gold, hàng hóa 500.000 đồng, vận chuyển 30.000 đồng | Giảm 50.000 đồng; tổng phải trả 480.000 đồng. | BR-01, BR-02 |
| TC-02 | Gold, hàng hóa 999.990 đồng, vận chuyển 0 đồng | Giảm 99.999 đồng. | BR-01 |
| TC-03 | Gold, hàng hóa 1.000.000 đồng, vận chuyển 30.000 đồng | Giảm đúng 100.000 đồng; tổng phải trả 930.000 đồng. | BR-01, BR-02, CON-01 |
| TC-04 | Gold, hàng hóa 1.000.010 đồng, vận chuyển 0 đồng | Mức giảm thô vượt giới hạn; số tiền giảm áp dụng là 100.000 đồng. | BR-01, CON-01 |
| TC-05 | Hạng Silver, hàng hóa 500.000 đồng, vận chuyển 30.000 đồng | Không có giảm giá thành viên; tổng phải trả 530.000 đồng. | BR-01 |
| TC-06 | Đã áp dụng mã A, sau đó nhập mã B | Mã B bị từ chối; mã A vẫn được giữ. | BR-03 |
| TC-07 | Gold, hàng hóa 999.999 đồng | Chưa thể chốt kết quả số tiền giảm cho tới khi xác nhận quy tắc làm tròn. | BR-01, ASM-01 |

TC-02, TC-03 và TC-04 lần lượt kiểm tra ngay dưới, đúng tại và ngay trên ngưỡng mà 10% giá trị hàng hóa đạt 100.000 đồng. TC-07 thể hiện một giới hạn quan trọng của phân tích: không nên tự đặt kết quả mong đợi cho trường hợp mà yêu cầu chưa quy định.

Ví dụ cũng còn câu hỏi về việc giảm giá thành viên có được kết hợp với mã khuyến mãi hay không, và giảm giá thành viên có được tính là một “mã khuyến mãi” theo BR-03 hay không. BR-03 chỉ nói về số mã được nhập; nó chưa đủ để kết luận chính sách cộng dồn hai loại ưu đãi. Cần xác nhận trước khi viết test case cho tổ hợp này.

## 5. Từ quy tắc đã phân tích đến thiết kế test case

Một quy tắc đã phân tích tốt cần cung cấp đủ dữ liệu để người khác có thể thiết kế và thực thi kiểm thử nhất quán. Mỗi test case nên chỉ rõ:

1. **Test ID và mục tiêu:** trường hợp đang kiểm tra quy tắc nào.
2. **Tiền điều kiện:** tài khoản, quyền, trạng thái hoặc cấu hình cần có trước khi chạy.
3. **Dữ liệu đầu vào:** giá trị cụ thể, đơn vị và dữ liệu liên quan.
4. **Thao tác hoặc sự kiện:** hành động kích hoạt quy tắc.
5. **Kết quả mong đợi:** giá trị, trạng thái, thông báo hoặc tác động dữ liệu có thể quan sát.
6. **Liên kết yêu cầu:** ID quy tắc, nguồn và phiên bản.
7. **Ghi chú:** giả định, phụ thuộc hoặc câu hỏi còn mở nếu có.

Việc nhận diện quy tắc cũng giúp chọn kỹ thuật thiết kế phù hợp:

- **Phân lớp tương đương:** nhóm các đầu vào có cách xử lý dự kiến giống nhau, chẳng hạn hạng Gold và các hạng còn lại.
- **Giá trị biên:** kiểm tra sát dưới, đúng tại và sát trên giới hạn, chẳng hạn ngưỡng giảm tối đa.
- **Bảng quyết định:** kiểm tra tổ hợp điều kiện như hạng thành viên, mã khuyến mãi và trạng thái đơn.
- **Chuyển trạng thái:** kiểm tra các trạng thái của đơn hoặc mã khuyến mãi trước và sau một thao tác.
- **Kiểm thử theo rủi ro:** ưu tiên quy tắc có ảnh hưởng lớn đến tiền, quyền truy cập, dữ liệu hoặc hoạt động kinh doanh.

Không phải quy tắc nào cũng cần mọi kỹ thuật. Chọn kỹ thuật theo cấu trúc điều kiện, mức độ rủi ro và hậu quả nếu quy tắc sai. Một quy tắc có nhiều điều kiện kết hợp thường phù hợp với bảng quyết định; một giới hạn số học thường cần kiểm thử giá trị biên.

## 6. Nhận diện điểm mơ hồ và mâu thuẫn

Một yêu cầu có vẻ dễ hiểu vẫn có thể thiếu thông tin để tạo kết quả mong đợi. Hãy đặc biệt chú ý các trường hợp sau:

| Dấu hiệu | Câu hỏi cần làm rõ |
|---|---|
| Từ định tính như “nhanh”, “hợp lệ”, “thường xuyên”, “đủ điều kiện” | Tiêu chí đo lường hoặc điều kiện cụ thể là gì? |
| Không có toán tử biên | Giá trị đúng bằng ngưỡng có được chấp nhận không? |
| Không nêu đơn vị hoặc độ chính xác | Giá trị dùng đơn vị nào và làm tròn theo quy tắc nào? |
| Không nêu múi giờ hoặc thời điểm hiệu lực | Dùng múi giờ nào; tính tại lúc tạo, xác nhận hay xử lý? |
| Không mô tả dữ liệu thiếu hoặc sai | Từ chối, dùng giá trị mặc định hay yêu cầu nhập lại? |
| Nhiều quy tắc cùng tác động một kết quả | Quy tắc nào được ưu tiên; có cho phép kết hợp không? |
| Không mô tả gửi lại hoặc xử lý đồng thời | Có tạo tác động trùng lặp hoặc ghi đè trạng thái không? |

Mâu thuẫn xuất hiện khi hai yêu cầu áp dụng cho cùng tình huống nhưng đưa ra kết quả không tương thích. Ví dụ, một tài liệu nói đơn chỉ được có một mã khuyến mãi, trong khi tài liệu khác cho phép cộng dồn mọi ưu đãi. Không tự chọn cách hiểu thuận tiện hơn. Ghi rõ phạm vi mâu thuẫn, nguồn và phiên bản của từng phát biểu, sau đó yêu cầu chủ sở hữu nghiệp vụ quyết định.

Một câu hỏi làm rõ hữu ích thường có cấu trúc:

- **Ngữ cảnh:** quy trình hoặc tình huống đang xét.
- **Nguồn:** câu yêu cầu và vị trí có liên quan.
- **Điểm chưa rõ:** cách hiểu nào đang thiếu hoặc xung đột.
- **Các khả năng:** những phương án có thể xảy ra, nếu đã xác định được.
- **Ảnh hưởng:** test case, dữ liệu, giao diện hoặc tích hợp bị tác động.
- **Người xác nhận và quyết định:** ai có thẩm quyền trả lời, câu trả lời được ghi ở đâu.

Trong lúc chờ quyết định, đánh dấu test case liên quan là cần làm rõ hoặc bị chặn. Không ghi một kết quả dự kiến dựa trên giả định mà không thể hiện rõ trạng thái đó.

## 7. Duy trì khả năng truy vết khi yêu cầu thay đổi

Truy vết nên đi theo cả hai chiều:

- Từ yêu cầu đến test case: mỗi quy tắc quan trọng có kiểm thử nào bao phủ?
- Từ test case về yêu cầu: test case này được tạo ra để kiểm chứng quy tắc hoặc rủi ro nào?

Có thể dùng ma trận đơn giản:

| Quy tắc | Test case | Trạng thái bao phủ | Ghi chú |
|---|---|---|---|
| BR-01 | TC-01, TC-02, TC-03, TC-04, TC-05, TC-07 | Một phần | TC-07 chờ xác nhận làm tròn. |
| BR-02 | TC-01, TC-03 | Có kiểm tra trực tiếp | Có thể bổ sung trường hợp thay đổi riêng phí vận chuyển. |
| BR-03 | TC-06 | Có kiểm tra luồng được mô tả | Cần làm rõ tương tác với giảm giá thành viên. |
| CON-01 | TC-03, TC-04 | Có kiểm tra biên | Đã có giá trị đúng tại và vượt giới hạn. |

Khi yêu cầu đổi, cập nhật phiên bản hoặc trạng thái của quy tắc, tìm tất cả test case liên quan để đánh giá lại. Test case có thể cần sửa dữ liệu, kết quả mong đợi hoặc tiền điều kiện. Nếu quy tắc bị loại bỏ, giữ dấu vết lịch sử theo quy trình quản lý yêu cầu của dự án thay vì âm thầm xóa liên kết.

Độ bao phủ có ý nghĩa được đánh giá theo quy tắc, điều kiện, ngoại lệ và rủi ro đã nhận diện. Số lượng test case lớn không đảm bảo yêu cầu đã được kiểm thử đầy đủ nếu các trường hợp quan trọng vẫn không có kiểm thử hoặc không có kết quả mong đợi rõ ràng.

## 8. Checklist trước khi chuyển sang thiết kế kiểm thử

- [ ] Đã xác định nguồn, phiên bản và người sở hữu của từng quy tắc quan trọng.
- [ ] Quy tắc được tách thành các phát biểu đủ nhỏ để kiểm chứng.
- [ ] Điều kiện, đầu vào, kết quả và ngoại lệ đã được ghi nhận.
- [ ] Miền dữ liệu, giới hạn, đơn vị và toán tử biên đã rõ.
- [ ] Điều kiện vai trò, thời gian, trạng thái và trình tự đã được xem xét.
- [ ] Các quy tắc tương tác, thứ tự ưu tiên và khả năng xung đột đã được kiểm tra.
- [ ] Giả định được đánh dấu riêng, có người phụ trách và cách xác nhận.
- [ ] Điểm mơ hồ hoặc mâu thuẫn có câu hỏi và trạng thái xử lý.
- [ ] Mỗi test case dự kiến có thể truy ngược về quy tắc hoặc rủi ro cụ thể.
- [ ] Những trường hợp chưa đủ căn cứ được đánh dấu cần làm rõ, không tự tạo kết quả mong đợi.

## Kết luận

Nhận diện chính xác quy tắc nghiệp vụ, ràng buộc và giả định giúp người thiết kế kiểm thử biết cần kiểm tra điều gì, với dữ liệu nào và dựa trên quyết định nào. Việc ghi nguồn, phân rã điều kiện, làm rõ ngoại lệ và duy trì truy vết tạo nền tảng để lựa chọn kỹ thuật kiểm thử phù hợp, tăng độ bao phủ có ý nghĩa và giảm nguy cơ bỏ sót hành vi quan trọng.
