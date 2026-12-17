# Liên kết giao dịch thanh toán với đơn và từng lần thử trả tiền

> **Trọng tâm bài học:** Liên kết đúng đơn, phiên bản nghĩa vụ, phần thanh toán, lần thử và giao dịch nguồn để giải thích được mọi khoản thu hoặc hoàn. **Nguyên tắc cốt lõi:** Danh tính lần truyền không thay danh tính tiền thật; chỉ bằng chứng đúng phạm vi, đúng loại tác động và được đối chiếu mới thay đổi số tổng của đơn.

## Mục tiêu học tập

- Phân biệt đơn, phần nghĩa vụ, lần thử, thao tác nguồn và thông báo bằng câu hỏi nghiệp vụ mà từng đối tượng trả lời.
- Thiết kế quan hệ truy vết từ giao dịch nguồn về đúng đơn và căn cứ tiền, kể cả khi một đơn dùng nhiều nguồn hoặc thử lại.
- Đối chiếu khoản thu, phân bổ và hoàn từng phần mà không đếm trùng thông báo hoặc che mất khoản thu thật thứ hai.
- Đặc tả phản hồi cho gửi lại, nội dung xung đột, kết quả chưa rõ và bằng chứng tiền đến muộn.
- Viết tiêu chí nghiệm thu bảo vệ đồng thời số tiền, quyền hàng, lượt ưu đãi và quyền truy cập dữ liệu giao dịch.

## 1. Một đơn, nhiều lần bấm trả tiền và nhiều loại bằng chứng

Khách đặt một đơn trị giá 750.000 đồng, mở màn hình trả tiền rồi mất kết nối. Khách quay lại, bấm trả tiền thêm lần nữa. Sau đó hệ thống nhận ba thông báo thành công. Có thể chỉ có một khoản thu được thông báo ba lần; cũng có thể đã có hai khoản thu thật và một thông báo lặp. Đếm số lần bấm, số màn hình hay số thông báo đều không đủ để biết cửa hàng đang giữ bao nhiêu tiền của khách.

Bài toán phân tích không chỉ là gắn một mã thanh toán vào đầu đơn. Cần dựng được đường đi từ **nghĩa vụ phải trả của đúng đơn, qua lần khách thử trả tiền, đến thao tác với nguồn tiền và bằng chứng kết quả**. Khi khách hỏi vì sao bị trừ tiền, nhân viên phải chỉ ra được khoản nào có thật, thuộc lần mua nào, đã dùng để đáp ứng nghĩa vụ nào và còn phải làm gì.

Bài này sử dụng mô hình nghiệp vụ giả định của một nhà bán lẻ. Khả năng giữ hạn mức, thu từng phần, hủy quyền thu hoặc hoàn về từng nguồn phụ thuộc hợp đồng tích hợp thực tế; người phân tích phải xác minh trước khi chọn. Các con số trong ví dụ là dữ kiện học tập, không phải chính sách chung của mọi cổng thanh toán.

Phạm vi tập trung vào:

- Một đơn và các phần nghĩa vụ tiền của nó, không giảng lại kỹ thuật phân tích nghiệp vụ cơ bản.
- Quan hệ giữa lần thử, giao dịch và thông báo kết quả.
- Liên kết đủ chi tiết để kiểm soát thu trùng, thu thiếu, tiền đến muộn và hoàn một phần.
- Ảnh hưởng của bằng chứng tiền đến quyền giữ hàng, trạng thái đơn và quyền lợi đã chốt.

Kết quả cần có là một mô hình mà từ mã đơn có thể tìm tất cả lần thử; từ một giao dịch nguồn có thể tìm đúng đơn và lần thử liên quan; từ một số tổng có thể truy lại các khoản tạo nên số đó. Đường truy vết phải tồn tại cả khi màn hình trả tiền đã đóng hoặc một thông báo chưa đến.

## 2. Tách đúng các danh tính trước khi nối chúng

### 2.1. Sáu đối tượng thường bị gộp vào một ô “thanh toán”

| Đối tượng | Câu hỏi nghiệp vụ được giải quyết | Không được mặc nhiên suy ra |
| :--- | :--- | :--- |
| Đơn hàng | Khách đang có cam kết mua nào với nhà bán? | Có mã đơn không chứng minh đã thu tiền. |
| Phiên bản nghĩa vụ tiền | Theo bản xác nhận nào, khách phải trả bao nhiêu và bằng tiền tệ nào? | Không phải mọi lần mở trang trả tiền đều tạo nghĩa vụ mới. |
| Phần thanh toán | Một phần nghĩa vụ được dự định đáp ứng bằng nguồn nào, số tiền nào? | Không mặc nhiên là dòng hàng, kiện giao hay một khoản thu đã có. |
| Lần thử trả tiền | Khách hoặc quy trình đã thử thực hiện phần thanh toán đó trong lần nào? | Khởi tạo hay kết thúc lần thử không đủ chứng minh tiền đã vào hoặc ra. |
| Giao dịch nguồn | Thao tác nào với nguồn tiền đang được yêu cầu hoặc đã có kết quả? | Thành công của giữ hạn mức không đồng nghĩa thành công của thu tiền. |
| Thông báo/bằng chứng | Hệ thống biết kết quả qua tài liệu hoặc sự kiện nào? | Một thông báo mới không nhất thiết là một khoản tiền mới. |

Phiên bản nghĩa vụ tiền có thể là bản chụp giá của đơn và các điều chỉnh đã được chấp thuận. Phần thanh toán là một hạt phân tích hữu ích khi một đơn dùng nhiều nguồn. Không nhất thiết phải thêm cả sáu bảng vào mọi hệ thống, nhưng các ý nghĩa này phải phân biệt được trong đặc tả và đối chiếu.

### 2.2. Những mã dễ bị dùng nhầm

- `order_id`: định danh đơn trong phạm vi nhà bán. Mã hiển thị cho khách có thể khác khóa nội bộ.
- `obligation_version`: xác định bản nghĩa vụ mà lần thử dựa vào. Nó giúp phát hiện một lần thử cũ đang cố thu theo số tiền đã bị thay đổi hợp lệ.
- `payment_part_id`: phần nghĩa vụ dành cho một nguồn hoặc phương thức. Ví dụ 100.000 từ số dư đã nạp và 650.000 từ thẻ.
- `attempt_id`: định danh lần thử của nghiệp vụ nhà bán. Không lấy mã phiên trình duyệt thay cho nó.
- `operation_id`: định danh thao tác thu, giữ hạn mức, hủy quyền thu hay hoàn mà nhà bán theo dõi.
- `source_transaction_ref`: tham chiếu giao dịch do nguồn thanh toán cung cấp, kèm phạm vi tài khoản và hệ thống phát hành.
- `delivery_id`: định danh một lần gửi thông báo. Nó nhận diện việc truyền bằng chứng, không phải định danh thay thế của khoản thu.

Cùng một giao dịch nguồn có thể xuất hiện trong nhiều lần gửi. Ngược lại, hai giao dịch nguồn khác nhau có thể cùng số tiền, cùng đơn và diễn ra rất gần nhau. Vì thế, quy tắc “cùng đơn và cùng tiền thì coi là trùng” có thể xóa nhầm một khoản thu thật.

## 3. Đặt quan hệ và số lượng đối tượng được liên kết

### 3.1. Quan hệ không phải một-đơn-một-giao-dịch

Một mô hình tham chiếu có thể diễn đạt như sau:

```mermaid
flowchart TD
    O["Đơn hàng"] --> V["Phiên bản nghĩa vụ đã chốt"]
    V --> P["Phần thanh toán và nguồn dự kiến"]
    P --> A["Lần thử trả tiền có danh tính riêng"]
    A --> T["Thao tác giữ hạn mức, thu hoặc hủy quyền thu"]
    T --> S["Tham chiếu nguồn trong đúng tài khoản"]
    S --> E["Bằng chứng kết quả đã xác minh"]
    E --> D{"Đúng loại, đúng tiền và chưa áp dụng?"}
    D -- "Chưa đủ căn cứ hoặc mâu thuẫn" --> X["Đối chiếu và giữ ngoại lệ chưa rõ"]
    D -- "Bằng chứng lặp" --> K["Giữ kết quả cũ, không cộng tiền lần nữa"]
    D -- "Khoản thu thật hợp lệ" --> C["Ghi một khoản thu thành công"]
    C --> L["Phân bổ vào đúng cấu phần nghĩa vụ"]
    C --> R["Hoàn theo nguồn thu và quyền hoàn riêng"]
    L --> B["Đối chiếu thiếu, thừa và điều kiện tiếp tục đơn"]
    R --> B
```

Mũi tên mô tả khả năng truy vết, không khẳng định mọi bên tích hợp đều có đúng cùng cấu trúc đối tượng. Phải lập bản ánh xạ giữa mô hình nghiệp vụ và dữ liệu thực tế của từng nguồn.

| Quan hệ | Quy tắc tham chiếu cho nhà bán trong bài | Tại sao cần |
| :--- | :--- | :--- |
| Đơn — lần thử | Một đơn có thể có nhiều lần thử; mỗi lần thử có một đơn đích rõ. | Phân biệt thử lại với một lần mua mới. |
| Lần thử — phần thanh toán | Lần thử phải chỉ rõ phần nghĩa vụ và số tiền xin xử lý. | Không lặp lại toàn bộ số tiền khi khách chỉ trả phần còn thiếu. |
| Lần thử — thao tác | Một lần thử có thể sinh nhiều thao tác thuộc các loại khác nhau. | Giữ hạn mức, thu và hủy quyền thu không phải cùng tác động. |
| Thao tác — bằng chứng | Một thao tác có thể có nhiều bằng chứng ở các thời điểm. | Mất một thông báo không làm mất danh tính thao tác. |
| Khoản thu — phân bổ | Tiền đã thu có thể được phân bổ về nhiều cấu phần nghĩa vụ. | Hỗ trợ một khoản thu trả cho nhiều dòng và phí. |
| Khoản hoàn — khoản thu | Mỗi khoản hoàn phải truy về nguồn thu được hoàn và quyền hoàn liên quan. | Ngăn lấy một khoản thu không liên quan để giải thích tiền hoàn. |

Nếu hệ thống cho phép một khoản chuyển khoản trả chung nhiều đơn, quan hệ khoản thu–đơn sẽ cần bảng phân bổ nhiều-nhiều. Đó là một mô hình khác với giả định “mỗi lần thử thuộc một đơn” ở đây. Không nhét nhiều mã đơn vào một chuỗi rồi bỏ qua hạn mức phân bổ; cũng không tự coi mọi cổng đều hỗ trợ thanh toán chung nhiều đơn.

### 3.2. Không dùng một liên kết để thay cho hai ý nghĩa

`attempt_id` cho biết khách đã thử theo hành trình nào. `collection_allocation` cho biết khoản thu thực tế được dùng để đáp ứng phần nghĩa vụ nào. Hai quan hệ này không thay nhau.

Ví dụ lần thử A2 dựa trên phần thanh toán P-CARD là 650.000 đồng. Nếu nguồn thực tế thu 660.000, vẫn phải ghi nhận bằng chứng 660.000, chỉ phân bổ tối đa phần hợp lệ và tách phần thừa. Không sửa số tiền giao dịch xuống 650.000 chỉ để nó khớp với ý định ban đầu.

Một khoản thu có thể được nhận diện trước khi tìm đủ đơn đích, chẳng hạn bản tin thiếu tham chiếu nhà bán. Phải giữ nó ở hàng đối chiếu chưa gán và chặn tự phân bổ sai; không tạo một đơn giả để có chỗ treo tiền. Sau xác minh, liên kết bổ sung cần lưu người hoặc quy tắc quyết định và lý do.

## 4. Hợp đồng dữ liệu tối thiểu để truy vết được

### 4.1. Dữ liệu của lần thử

| Nhóm dữ liệu | Nội dung cần đặc tả | Ví dụ trong bài |
| :--- | :--- | :--- |
| Danh tính | Mã lần thử, nhà bán, đơn, chủ thể có quyền thực hiện. | A2, cửa hàng SHOP-1, O-2402, khách C17. |
| Căn cứ tiền | Phiên bản nghĩa vụ, phần thanh toán, số tiền, tiền tệ, đơn vị lưu tiền. | v1, P-CARD, 650.000 VND, số nguyên đồng. |
| Hành trình | Kênh khởi tạo, lần thử trước liên quan, lý do tạo lần mới. | Web, thay A1 sau kết quả cuối đã xác minh. |
| Nhận diện gửi lại | Khóa thao tác khởi tạo và ràng buộc nội dung. | Cùng khóa/cùng nội dung trả lại A2. |
| Liên kết nguồn | Loại nguồn, phạm vi tài khoản, mã phiên hoặc đối tượng nguồn nếu có. | Cổng G, tài khoản M1, tham chiếu phiên PS-2. |
| Thời điểm | Tạo, cập nhật, hạn hành trình nếu áp dụng, mốc bằng chứng cuối. | Không lấy đồng hồ trình duyệt làm bằng chứng tiền. |
| Kết quả | Trạng thái xử lý lần thử, lý do, các thao tác và số tổng liên quan. | Kết thúc thành công qua C2, không suy từ trang chuyển hướng. |

Khóa chống gửi lại khởi tạo không phải mật khẩu truy cập kết quả. Có mã A2 hoặc biết một khóa yêu cầu không tự trao quyền xem đơn, số tiền hay dữ liệu nguồn. Lần truy vấn và lần thao tác phải kiểm tra chủ thể, phạm vi cửa hàng và đơn đích.

### 4.2. Dữ liệu của thao tác và giao dịch

Mỗi thao tác nên giải thích được ít nhất các trường sau bằng ngôn ngữ nghiệp vụ:

| Trường/nhóm | Ý nghĩa và quy tắc |
| :--- | :--- |
| Loại thao tác | Phân biệt giữ hạn mức, thu tiền, hủy quyền thu, hoàn tiền hoặc loại khác đã được hợp đồng hỗ trợ. |
| Định danh thao tác nhà bán | Ổn định qua các lần truyền lại cùng mục đích; không sinh mới chỉ vì mất phản hồi. |
| Đơn và lần thử gốc | Có thể tra ngược; trường hợp đối chiếu bổ sung phải có trạng thái chưa xác định rõ ràng. |
| Tham chiếu cha | Khoản thu có thể dựa trên quyền thu; khoản hoàn dựa trên khoản thu gốc và nghĩa vụ hoàn. |
| Số tiền dự định và số tiền được xác nhận | Lưu đủ để phát hiện sai lệch, không ghi đè ý định bằng thực tế hoặc ngược lại. |
| Tiền tệ và đơn vị | Đối chiếu trong cùng đơn vị; không so sánh hai số nguyên mà bỏ qua tiền tệ. |
| Phạm vi nguồn | Nhà cung cấp, môi trường, tài khoản nhà bán và tham chiếu nguồn. |
| Trạng thái và căn cứ | Trạng thái nguồn, cách ánh xạ nghiệp vụ, bằng chứng được dùng, thời điểm có hiệu lực. |
| Tác động đã áp dụng | Đã cộng vào tổng thu/hoàn nào, theo khóa tác động nào; không chỉ có cờ “đã nhận bản tin”. |
| Ngoại lệ | Sai số tiền, sai tiền tệ, chưa gán đơn, hai khoản thu thành công hoặc bằng chứng mâu thuẫn. |

Không lưu số thẻ đầy đủ, thông tin xác thực hay dữ liệu bí mật chỉ để tạo liên kết. Dùng tham chiếu an toàn phù hợp tích hợp; màn hình nhân viên chỉ cần thông tin giúp đối chiếu theo quyền. Khi buộc lưu bằng chứng nguồn, đặc tả cả nội dung phải che hoặc loại khỏi log và bản xuất.

### 4.3. Thời gian không thay được danh tính

Cần phân biệt lúc người mua thao tác, lúc nguồn xử lý, lúc nhà bán nhận bằng chứng và lúc nhà bán áp dụng tác động. Một thông báo đến muộn có thể nói về khoản thu đã xảy ra trước đó. Sắp xếp theo giờ nhận không tự tạo được thứ tự nhân quả.

Mã giao dịch cũng không phải một chuỗi duy nhất đúng ở mọi nơi. Nếu hai tài khoản nhà bán có thể dùng cùng giá trị tham chiếu cục bộ, khóa nhận diện phải bao gồm phạm vi đó. Bản thử nghiệm không được cập nhật tiền của đơn thật chỉ vì có mã giống nhau.

## 5. Trạng thái lần thử không phải trạng thái tiền của đơn

### 5.1. Một bảng trạng thái có nghĩa rõ ràng

Bảng sau là quy ước thiết kế của bài, không phải danh sách trạng thái bắt buộc của nhà cung cấp:

| Trạng thái lần thử | Ý nghĩa được phép kết luận | Việc vẫn phải kiểm tra |
| :--- | :--- | :--- |
| Đã tạo | Có một lần thử được nhận diện và căn cứ tiền. | Chưa chắc nguồn đã nhận yêu cầu. |
| Cần khách tiếp tục | Hành trình đang đòi hỏi thao tác hợp lệ của khách. | Không kết luận tiền đã thu từ việc khách mở trang. |
| Đang xử lý | Có quy trình hoặc yêu cầu nguồn chưa có kết quả cuối đủ tin cậy. | Còn khả năng tiền được thu; chặn thử mới theo chính sách rủi ro đã chốt. |
| Chưa rõ kết quả | Nhà bán thiếu hoặc có mâu thuẫn bằng chứng. | Cần đối chiếu, không chuyển thành thất bại chỉ vì hết thời gian chờ nội bộ. |
| Kết thúc không thu được | Đã có kết luận cho lần thử theo hợp đồng và bằng chứng xác minh. | Không xóa hồ sơ; bằng chứng tiền thật mâu thuẫn về sau phải được xử lý ngoại lệ. |
| Kết thúc có kết quả thu | Các thao tác thu liên quan đã có kết quả đủ căn cứ theo quy ước. | Cần đối chiếu số tiền, tiền tệ, phân bổ và tổng ở đầu đơn. |

Một lần thử có thể kết thúc sau khi tạo quyền thu nhưng chưa thực thu, nếu hành trình nhà bán tách hai mốc. Khi đó nhãn và cột tiền phải nói đúng “đã giữ hạn mức” thay vì “đã trả”. Không thiết kế một trạng thái thành công duy nhất mà mọi màn hình đều hiểu theo cách khác nhau.

### 5.2. Tổng hợp đơn từ thao tác đúng loại

Một số tổng tham chiếu, trong cùng tiền tệ, có thể định nghĩa:

```text
Đã thu thực tế = tổng số tiền của các thao tác thu thành công được xác minh
Đã hoàn thực tế = tổng số tiền của các thao tác hoàn thành công được xác minh
Thu ròng thực tế = Đã thu thực tế - Đã hoàn thực tế
```

Quyền thu còn hiệu lực và tiền đang chờ thu là các chỉ tiêu riêng. Hoàn đang chờ là nghĩa vụ/tác vụ đang xử lý, chưa được trừ khỏi số tiền thực tế đã hoàn. Có thể hiển thị số dự kiến sau hoàn, nhưng phải gắn nhãn để không khiến khách tưởng đã nhận tiền.

Để quyết định còn thiếu bao nhiêu cho đơn, cần thêm **nghĩa vụ hiện hành và phần thu được phân bổ hợp lệ**. Không phải mọi tiền đang nằm ở cửa hàng đều là tiền được phép dùng cho đơn. Khoản thu thừa hoặc chưa gán phải có vị trí riêng.

Nếu dùng công thức phần nghĩa vụ chưa được đáp ứng, phải nói rõ nó xét trước hay sau điều chỉnh, có gồm khoản hoàn đã duyệt và có coi nguồn số dư là thanh toán hay giảm giá. Không đem thu ròng sau trả hàng so trực tiếp với tổng gốc rồi kết luận khách còn nợ phần đã được chấp thuận hoàn.

## 6. Thử lại mà không nhân đôi khoản thu

### 6.1. Phát lại cùng thao tác và tạo lần thử mới là hai quyết định

| Tình huống | Cách xử lý tham chiếu | Điều không được làm |
| :--- | :--- | :--- |
| Cùng khóa khởi tạo, cùng đơn, cùng phần tiền và cùng nội dung | Trả lại lần thử đã được tạo, cùng danh tính và kết quả phù hợp quyền truy cập. | Sinh A2, A3 cho mỗi lần HTTP được gửi. |
| Cùng khóa nhưng đổi số tiền, tiền tệ hoặc nguồn có ý nghĩa | Trả xung đột và hướng sang quy trình xác nhận mới hợp lệ. | Ghi đè lần thử cũ để khớp với dữ liệu mới. |
| Trang nguồn đóng hoặc người mua quay về trước khi có bằng chứng cuối | Khôi phục đúng lần thử và đối chiếu trạng thái. | Coi đóng trang là giao dịch thất bại chắc chắn. |
| Lần thử đã kết thúc không thu được, đủ điều kiện thử mới | Tạo lần thử mới liên kết với lần trước và phần nghĩa vụ còn hợp lệ. | Xóa lần trước hoặc đổi mã nguồn của nó sang giao dịch mới. |
| Khách chủ động mua lần nữa | Một ý định mua và đơn mới theo quy trình đặt hàng. | Gắn khoản thu của đơn mới vào đơn cũ chỉ vì giỏ giống nhau. |
| Thu của lần thử cũ xuất hiện sau khi lần mới thành công | Ghi nhận cả bằng chứng tiền thật, tính phần thừa và mở xử lý. | Bỏ khoản cũ vì lần thử đã mang nhãn thất bại. |

Chính sách cho phép tạo lần thử mới khi một lần cũ còn chưa rõ là quyết định rủi ro cụ thể của nhà bán. Mô hình thận trọng của ví dụ chính yêu cầu đối chiếu và kết luận lần cũ trước. Nếu tích hợp không thể bảo đảm kết luận cuối hoặc vẫn cho phép thử mới, phải đặc tả nhánh nhiều khoản thu thành công và việc hoàn/bù, không chỉ dựa vào nút bị vô hiệu hóa trên giao diện.

### 6.2. Khóa chống lặp phải khớp mục đích

Có thể cần khóa riêng cho khởi tạo lần thử, yêu cầu thu của một thao tác và yêu cầu hoàn của một nghĩa vụ. Không dùng một khóa “thanh toán O-2402” cho mọi loại tác động vì hủy quyền thu và hoàn khoản đã thu có ý nghĩa khác nhau.

Ngược lại, thay khóa chỉ để gửi lại sau mất phản hồi có thể tạo tác động thứ hai. Đặc tả nên nói: cùng yêu cầu nghiệp vụ giữ danh tính nào, phạm vi nội dung tương đương là gì, khi nào trả kết quả cũ, khi nào trả xung đột và cách phục hồi khi dấu vết chống lặp trực tuyến đã được rút gọn.

Thời gian giữ kết quả chống lặp của nguồn không thay cho lịch sử tiền của nhà bán. Sau khi không còn được phép gửi lại một khóa cũ, hệ thống vẫn cần biết đơn nào đã thu, tham chiếu nào đang đối chiếu và nghĩa vụ nào chưa giải quyết.

## 7. Tiếp nhận kết quả theo bằng chứng, không theo số thông báo

### 7.1. Chuỗi kiểm tra nghiệp vụ

Một luồng tham chiếu cho bản tin hoặc kết quả tra cứu gồm:

1. Xác minh nguồn gửi và phạm vi tài khoản/môi trường theo hợp đồng tích hợp.
2. Nhận diện giao dịch nguồn và loại thao tác mà bằng chứng mô tả.
3. Tra thao tác nhà bán, lần thử, phần thanh toán, đơn và bản nghĩa vụ liên quan.
4. Đối chiếu số tiền, tiền tệ và quan hệ cha nếu cần.
5. Phân biệt bằng chứng lặp, cập nhật hợp lệ, kết quả mâu thuẫn và giao dịch thật mới.
6. Áp dụng tác động kinh tế đúng một lần theo danh tính giao dịch và quy tắc loại thao tác.
7. Tính lại tổng phân bổ, tình trạng thiếu/thừa, điều kiện tiếp tục đơn và ngoại lệ còn mở.
8. Lưu dấu vết để cùng bằng chứng đến lại không làm tăng tiền, số lượng giữ hàng hay lượt dùng mã.

Kiểm tra xác thực bản tin là cần thiết nhưng không đủ. Một bản tin thật của tài khoản M2 vẫn không được cập nhật đơn thuộc M1. Một bản tin đúng đơn nhưng sai tiền tệ không được ép sang số tiền VND bằng cách giữ nguyên con số.

### 7.2. Ba lớp trùng cần phân biệt

| Lớp | Ví dụ | Cách tránh tác động sai |
| :--- | :--- | :--- |
| Trùng lần gửi | D-101 được nguồn truyền lại. | Nhận diện lần gửi đã xử lý; không thực hiện lại bước kinh tế. |
| Khác lần gửi nhưng cùng giao dịch | D-101 và D-102 cùng báo khoản thu C2. | Đối chiếu khóa giao dịch nguồn và tác động đã ghi; tổng thu chỉ cộng C2 một lần. |
| Hai khoản thu thật | C2 và C3 cùng thu 650.000 cho P-CARD. | Không gộp; ghi nhận cả hai, xác định tiền thừa và xử lý theo chính sách đã được chốt. |

Chỉ lưu danh sách `delivery_id` đã nhận sẽ bỏ sót lớp thứ hai. Chỉ chặn theo `order_id` sẽ bỏ sót mô hình thu nhiều phần hợp lệ và có thể che khoản thu thật thứ hai. Tính đúng phải dựa vào cả danh tính lẫn ý nghĩa tác động.

### 7.3. Bằng chứng thiếu hoặc mâu thuẫn

Khi không tìm được lần thử nhưng có khoản thu hợp lệ, đưa khoản vào đối chiếu chưa gán; không bỏ mất tiền. Khi có hai bản tin trái nhau cho cùng tham chiếu, giữ lịch sử, xác minh với nguồn và chặn hành động có nguy cơ lặp trong phạm vi liên quan. Không chọn bản đến sau chỉ vì nó đến sau.

Kết quả chuyển hướng của trình duyệt có thể dùng để cập nhật trải nghiệm “đang xác minh”, không tự là bằng chứng đủ cho mọi quyết định giao hàng. Cửa nào cho phép chuyển đơn sang bước tiếp theo phải nêu nguồn bằng chứng và mức chắc chắn cần có, thay vì để mỗi màn hình tự diễn giải.

## 8. Ví dụ hoàn chỉnh: hai nguồn tiền, hai lần thử thẻ và một lần trả áo

### 8.1. Dữ kiện và chính sách của ca chính

Đơn O-2402, phiên bản nghĩa vụ v1, đã được khách xác nhận và nhà bán chấp nhận theo quy trình của ca. Đơn có hai áo L1 và một bình L2. Giá, ưu đãi và phí đã chốt:

| Thành phần | Trước giảm | Giảm được phân bổ | Phải trả |
| :--- | ---: | ---: | ---: |
| L1: hai áo, mỗi áo 300.000 | 600.000 | 60.000 | 540.000 |
| L2: một bình | 200.000 | 20.000 | 180.000 |
| Phí giao toàn đơn | 30.000 | 0 | 30.000 |
| Tổng | 830.000 | 80.000 | 750.000 |

Giảm 80.000 được phân bổ theo giá hàng 600.000/200.000; mỗi áo thực trả 270.000. Phí giao không nhân theo số lần giao. Số dư đã nạp trong ca là nguồn thanh toán có giá trị 100.000, **không phải một khoản giảm giá bổ sung**.

Khách chọn P-BALANCE = 100.000 và P-CARD = 650.000. Quy tắc phân bổ nguồn được chốt: số dư trả 100.000 cho L2; thẻ trả L1 540.000, L2 80.000 và phí 30.000. Ca cho hoàn áo theo phân bổ gốc, không hoàn phí giao và không xét lại mức giảm phần hàng còn giữ.

Nhà bán trong ca kiểm tra tiền thẻ đủ trước khi bàn giao hàng. Quyền giữ hàng và điều kiện ưu đãi được quản lý riêng; hành vi mở lại trang thẻ không cấp thêm quyền. Thời hạn hành trình thẻ không tự xóa cam kết đã chấp nhận hoặc xóa nghĩa vụ xử lý tiền đang chưa rõ.

### 8.2. Các lần thử và thao tác

| Lần thử | Phần nghĩa vụ | Thao tác/kết quả nguồn | Kết luận nghiệp vụ |
| :--- | :--- | :--- | :--- |
| B1 | P-BALANCE, 100.000 | BC1 trừ số dư thành công 100.000. | Phân bổ 100.000 cho L2, không giảm lại giá hàng. |
| A1 | P-CARD, 650.000 | Khởi tạo nhưng mất phản hồi; ban đầu chưa rõ. Sau đối chiếu, nguồn xác nhận kết thúc không thu. | Giữ A1 trong lịch sử; chỉ sau kết luận này mới cho A2 theo chính sách ca. |
| A2 | P-CARD, 650.000 | C2 thu thành công 650.000. | Đáp ứng phần thẻ còn thiếu; A2 liên kết A1 là lần thử trước. |

Hai bản tin D2 và D3 đều báo C2 thành công. D3 có mã gửi khác nhưng tham chiếu cùng khoản thu. Cửa hàng ghi nhận hai bằng chứng, chỉ một tác động thu C2 = 650.000. Lần người mua tải lại kết quả A2 cũng không tạo thao tác thu mới.

### 8.3. Sổ thu và phân bổ sau khi trả đủ

| Khoản thu | Nguồn | L1 | L2 | Phí | Tổng phân bổ |
| :--- | :--- | ---: | ---: | ---: | ---: |
| BC1 | Số dư đã nạp | 0 | 100.000 | 0 | 100.000 |
| C2 | Thẻ | 540.000 | 80.000 | 30.000 | 650.000 |
| Tổng | Hai nguồn | 540.000 | 180.000 | 30.000 | 750.000 |

Các kiểm tra phải đồng thời đúng:

- Tổng phần thanh toán dự kiến bằng 100.000 + 650.000 = 750.000.
- Tổng thu thành công có căn cứ bằng 750.000, không phải 1.400.000 vì D3.
- Tổng phân bổ của BC1 không vượt khoản trừ số dư thực tế của nó.
- Tổng phân bổ của C2 không vượt số thẻ đã thu của C2.
- Theo từng cấu phần, phân bổ không vượt số phải trả đã chốt.
- Mỗi phần nghĩa vụ được đáp ứng một lần, dù có ba lần thử B1/A1/A2.

Nhân viên có thể trả lời: A1 không tạo khoản thu theo kết quả đã xác minh; A2 tạo C2; D2/D3 chỉ là hai bằng chứng của C2. Đây là lời giải thích mạnh hơn câu “đơn đã thanh toán”.

### 8.4. Hai lần giao và một lần trả một phần

Kho giao một áo và bình trong kiện S1, áo còn lại trong S2. Tách giao không tạo P-CARD mới và không thu lại phí. Khách trả một áo thuộc S1; quyền hoàn RF-ENT-1 được duyệt 270.000 theo giá thực trả của áo đó.

Lệnh hoàn R1 liên kết:

```json
{
  "order_id": "O-2402",
  "obligation_version": "v1",
  "refund_entitlement": "RF-ENT-1",
  "return_scope": {"line_id": "L1", "quantity": 1, "fulfillment_id": "S1"},
  "source_collection_ref": "C2",
  "originating_payment_attempt": "A2",
  "refund_operation_id": "R1",
  "amount": 270000,
  "currency": "VND"
}
```

Đây là mẫu dữ liệu bàn giao nghiệp vụ, không phải lời gọi API. R1 có danh tính thao tác hoàn riêng; nó chỉ tham chiếu A2 để truy vết nguồn thu, không biến thành “lần thử trả tiền A2” lần nữa. Các lần truyền R1 sau lỗi kết nối vẫn cần giữ cùng mục đích và được đối chiếu trước khi tạo lần thử hoàn thay thế.

Khi R1 đang chờ, số đã hoàn thực tế vẫn 0, số hoàn đang xử lý là 270.000. Khi xác nhận R1 thành công, số đã hoàn là 270.000. Một bản tin hoàn lặp không nâng lên 540.000.

| Chỉ tiêu cuối ca | Số tiền | Căn cứ |
| :--- | ---: | :--- |
| Tổng gốc đã chốt | 750.000 | v1 và ba cấu phần giá. |
| Đã thu thực tế | 750.000 | BC1 100.000 + C2 650.000. |
| Đã hoàn thực tế | 270.000 | R1 từ C2 cho một áo L1/S1. |
| Thu ròng | 480.000 | 750.000 − 270.000. |
| Hàng khách còn giữ | 450.000 | Một áo 270.000 + bình 180.000. |
| Phí không hoàn | 30.000 | Chính sách cụ thể của ca. |

450.000 + 30.000 = 480.000 giúp đối chiếu quyền lợi với tiền. Không giảm “đã thu C2” xuống 380.000 để phản ánh hoàn; phải giữ C2 = 650.000 và R1 = 270.000. Nguồn số dư BC1 vẫn nguyên 100.000 vì áo trả được phân bổ toàn bộ vào thẻ theo quy tắc đã nêu.

### 8.5. Nhánh ngoại lệ độc lập: A1 có khoản thu thật đến muộn

Giả sử có bằng chứng mới xác minh rằng A1 thực tế tạo C1 = 650.000, dù kết luận trước đó là không thu. Đây là nhánh thay thế, không phải dữ kiện được cộng ngầm vào kết quả cuối của ca chính.

Cần ghi nhận C1 riêng, gắn A1 và mở ngoại lệ kết luận mâu thuẫn. Nếu BC1 và C2 đã đáp ứng đủ 750.000, C1 tạo thêm 650.000 chưa được phép phân bổ vào nghĩa vụ đã đủ. Không tạo đơn thứ hai, không cấp thêm một bình, không coi C1 là bản tin lặp của C2 vì chúng cùng số tiền.

Giả định nhà bán quyết định hoàn đủ khoản thừa C1, tạo nghĩa vụ hoàn riêng và lệnh R-EXTRA = 650.000 từ C1. Nếu cả R-EXTRA và R1 của áo đều thành công, tổng đã thu là 1.400.000, tổng hoàn là 920.000 và thu ròng vẫn 480.000. Trong lúc R-EXTRA chờ, phải hiện khoản thừa đang xử lý, không báo tiền đã về khách.

Nhánh này cho thấy nhãn lần thử không được che tiền thật và số lượng đơn đúng không đủ chứng minh thanh toán đúng. Một đơn vẫn có thể bị thu thừa nếu không đối chiếu mọi giao dịch nguồn.

### 8.6. Bản bàn giao và lý do chọn thiết kế

Bộ hồ sơ sau đủ để người kiểm thử dựng lại ca chính mà không cần đoán ý nghĩa từ tên trường:

| Phạm vi cần tra | Quan hệ và kết quả bàn giao | Điều phải kiểm chứng |
| :--- | :--- | :--- |
| Nghĩa vụ O-2402/v1 | L1 540.000, L2 180.000, phí 30.000; P-BALANCE 100.000, P-CARD 650.000. | Tổng nguồn dự kiến và tổng nghĩa vụ đều bằng 750.000, cùng VND. |
| Lịch sử lần thử | B1 → BC1; A1 → kết luận không thu; A2 liên kết A1 → C2. | Không xóa A1; không hiểu A2 là đơn thứ hai hoặc khoản thu lần hai của toàn bộ đơn. |
| Bằng chứng thẻ | D2 và D3 cùng trỏ C2 trong một phạm vi nguồn/tài khoản; C2 thành công 650.000. | C2 chỉ có một tác động vào sổ thu dù cả hai thông báo được lưu. |
| Phân bổ | BC1 → L2 100.000; C2 → L1 540.000, L2 80.000, phí 30.000. | Mỗi nguồn bảo toàn tổng của nó; không phân bổ BC1 vào áo chỉ vì còn dư địa hoàn. |
| Trả và hoàn | L1/S1 × 1 → RF-ENT-1 270.000 → R1 → C2/A2. | Hoàn áo có quyền, lượng và nguồn gốc; R1 đang chờ khác R1 thành công. |
| Kết quả cuối | Thu 750.000; hoàn 270.000; ròng 480.000; hàng giữ 450.000 và phí 30.000. | Không sửa thu gốc, không tăng tồn bán lại hoặc lượt mã chỉ từ bằng chứng hoàn. |

Bốn lựa chọn thiết kế có chủ đích:

1. **Giữ bản nghĩa vụ v1 bất biến:** A1 và A2 phải giải thích được vì sao cùng xin thu 650.000; mở lại giỏ hoặc đổi giá danh mục không được viết lại căn cứ khách đã xác nhận.
2. **Tách lần thử khỏi giao dịch nguồn:** một lần thử chưa rõ có thể được đối chiếu thêm, còn hai khoản thu thật phải tồn tại riêng. Cách này tránh cả việc đếm D3 lần hai lẫn bỏ C1 nếu nhánh ngoại lệ xảy ra.
3. **Lưu phân bổ nguồn đến cấu phần:** mỗi áo được trả hoàn toàn bằng thẻ trong ca, nên R1 truy về C2 chứ không chọn ngẫu nhiên nguồn số dư. Quy tắc phân bổ giúp kiểm tra quyền hoàn trước khi tạo thao tác.
4. **Tách nghĩa vụ hoàn, lệnh hoàn và kết quả:** phê duyệt 270.000 không có nghĩa khách đã nhận tiền. Hạn mức đang xử lý phải được bảo vệ để không tạo thêm một lệnh độc lập khi phản hồi R1 bị mất.

Ba ca kiểm chứng gắn trực tiếp bản bàn giao:

- **Cho trước** D2 đã ghi C2 thành công, **khi** D3 hoặc lần truyền lại D2 đến, **thì** tổng thu vẫn 750.000 và không thêm quyền hàng/lượt mã, vì chúng cùng chứng minh một khoản C2.
- **Cho trước** R1 đang chờ 270.000, **khi** người dùng mở lại trang hoàn, **thì** trả đúng hồ sơ R1 và trạng thái đang xử lý; không tạo nghĩa vụ hoặc lệnh hoàn độc lập mới cho cùng áo.
- **Cho trước** nhánh ngoại lệ đã xác minh C1 thật 650.000, **khi** C2 đã đáp ứng đủ phần thẻ, **thì** ghi C1 là khoản riêng cần xử lý thừa; không gộp vào C2, không cấp thêm hàng và không tự báo hoàn thành công trước bằng chứng cuối.

## 9. Tiền phải tác động đúng đến đơn, tồn và ưu đãi

### 9.1. Bảng quyết định nối sang nghiệp vụ đặt hàng

| Bằng chứng nhận được | Điều phải kiểm tra trên đơn | Kết quả tham chiếu |
| :--- | :--- | :--- |
| Thu đủ, đúng phần và đúng bản nghĩa vụ | Đơn còn hiệu lực, điều kiện giữ hàng và cửa tiền đã đáp ứng chưa? | Cho bước tiếp theo nếu mọi điều kiện đều đạt; không chỉ dựa vào tiền. |
| Thu đúng đơn nhưng theo bản tiền cũ | Bản mới đã được chấp nhận chưa, còn thiếu/thừa bao nhiêu? | Đối chiếu điều chỉnh hoặc phần thu thừa, không sửa lịch sử giá. |
| Thu sau khi đơn dừng do không giữ được hàng | Có quyết định phục hồi hợp lệ và quyền mới không? | Không tự hồi sinh đơn; giữ nghĩa vụ tiền hoặc hoàn theo phương án đã được phép. |
| Thu thừa vì hai lần thử thành công | Phần nghĩa vụ đã được đáp ứng bởi các khoản nào? | Giữ tiền thừa riêng và xử lý, không tăng số lượng hàng. |
| Hoàn do trả một phần thành công | Quyền hoàn nào được đáp ứng, phần hàng nào? | Cập nhật tiền hoàn; hàng bán lại chỉ tăng sau bằng chứng kho phù hợp. |
| Lần thử thất bại | Có lần thử khác đã thu hay nguồn khác đã trả đủ chưa? | Chỉ cập nhật đúng lần thử và số tổng có căn cứ, không đẩy cả đơn về chưa trả một cách máy móc. |

Một thông báo thanh toán không có thẩm quyền tự tạo thêm lượt mã hay chiếm lại món cuối đã được cấp hợp lệ cho khách khác. Nếu mô hình nhà bán cho phép thu trước khi chấp nhận đơn, phải có nhánh không nhận được đơn và nghĩa vụ hoàn; nếu mô hình chấp nhận trước thu, phải có chính sách quản lý thời hạn quyền hàng và nợ tiền. Không pha hai mô hình để suy ra kết quả thuận tiện.

### 9.2. Sửa giỏ trong lúc còn lần thử đang chạy

Bản xác nhận v1 tạo A1 với số tiền X. Sau đó khách muốn đổi giỏ thành v2 với số tiền Y. Cần quyết định v1 đã là cam kết được chấp nhận hay mới là báo giá và việc đổi có được phép ở mốc hiện tại không.

- Nếu v1 chưa được chấp nhận, v2 là phương án mới phải xác nhận đúng quy trình; tiền đến cho v1 không tự chấp nhận v2.
- Nếu v1 đã được chấp nhận, sửa đơn tạo điều chỉnh có căn cứ, không ghi đè bản gốc và không thay ngầm số tiền của A1.
- Nếu nguồn đang xử lý A1 chưa rõ, phải đối chiếu trước hoặc quản lý rủi ro tiền thừa/thiếu khi có A2, không chỉ xóa nút thẻ cũ.
- Nếu khách gửi lại cùng khóa nhưng mang v2, trả xung đột rõ ràng thay vì “giúp” họ bằng một giao dịch mới không được xác nhận.

## 10. Ngoại lệ cần có chủ sở hữu và đường thoát

### 10.1. Khoản thu thiếu liên kết

Có số tiền vào tài khoản nhận nhưng thiếu mã đơn đủ chắc chắn. Nhân viên không được ghép theo tên khách gần giống hoặc chọn đơn có tổng tiền gần nhất. Cần danh mục căn cứ được chấp nhận, phạm vi quyền ghép và hàng đối chiếu chưa gán.

Quyết định ghép bổ sung phải lưu khoản nguồn, đơn đích, số tiền phân bổ, người/quy tắc xác minh, thời điểm và lý do. Nếu chưa đủ bằng chứng thì giữ chưa gán; không đánh dấu đơn đã trả chỉ để làm sạch báo cáo.

### 10.2. Một đơn có hai nguồn cùng thành công

Có thể là chia nguồn hợp lệ hoặc thu trùng. Phân biệt bằng phần thanh toán đã được xác nhận và tổng nghĩa vụ. Hai khoản 100.000 + 650.000 là hợp lệ trong ca chính; hai khoản thẻ 650.000 cho cùng P-CARD không tự hợp lệ. Cần nhìn phân bổ, không chỉ số phương thức.

Khi hoàn thừa, tham chiếu khoản thu phải đúng nguồn của phần được hoàn. Nếu nguồn không hỗ trợ cách hoàn mong muốn, mở phương án xử lý có phê duyệt và bằng chứng riêng, không ghi một khoản hoàn thẻ giả để che chuyển tiền bằng kênh khác.

### 10.3. COD không phải xác nhận tiền từ trang trả tiền

Với một nhánh COD, tạo lần thử hoặc chỉ dẫn thu hộ không chứng minh đã thu. Giao thành công, đối tác xác nhận thu hộ và đối soát chuyển tiền cho nhà bán là các bằng chứng khác nhau. Hợp đồng phải định nghĩa chỉ tiêu “khách đã trả” và “nhà bán đã nhận” từ nguồn nào.

Nếu khách đã trả COD nhưng khoản đối soát chưa về, không tự yêu cầu khách trả lần nữa. Cũng không coi mọi kiện giao thành công là một giao dịch thu thành công đúng số tiền. Liên kết chứng từ thu hộ với đơn, kiện/phần tiền và tài liệu đối soát phù hợp.

### 10.4. Đổi nguồn không xóa nguồn cũ

Khách chuyển từ thẻ sang chuyển khoản khi lần thẻ chưa rõ. Nếu cho phép, phải theo dõi riêng nguồn cũ và mới, kiểm soát tổng phân bổ và xử lý trường hợp cả hai thành công. Thay `method = BANK_TRANSFER` trên A1 không được làm mất tham chiếu thẻ đang có khả năng tạo tiền.

### 10.5. Nguồn khẳng định sửa kết quả đã công bố

Giữ nguyên bằng chứng từng thời điểm và ghi nhận quyết định đính chính có thẩm quyền. Có thể cần đảo tác động sai và áp dụng tác động đúng bằng bản ghi điều chỉnh; không xóa lịch sử đã từng hiển thị cho khách. Cách xử lý cụ thể phải căn cứ loại giao dịch và hợp đồng nguồn, không coi mọi bản tin muộn đều là đính chính.

## 11. Bản bàn giao cho sản phẩm, vận hành và kiểm thử

### 11.1. Màn hình theo đơn

Nên có ba tầng mà nhân viên đủ quyền có thể mở:

1. **Tóm tắt:** tổng gốc/hiện hành có nhãn, đã thu, hoàn thành công, hoàn đang chờ, thiếu/thừa và ngoại lệ.
2. **Lần thử:** thời điểm, nguồn, số tiền dự định, căn cứ phiên bản, trạng thái và lý do; không che lần thất bại.
3. **Giao dịch:** loại thao tác, tham chiếu nguồn trong phạm vi tài khoản, số tiền xác nhận, bằng chứng, tác động đã áp dụng và quan hệ khoản thu–hoàn.

Khách hàng không cần xem toàn bộ mã đối chiếu nội bộ. Họ cần kết quả đúng, số tiền và hành động tiếp theo rõ ràng. Một trạng thái “đang xác minh khoản trả tiền trước” tốt hơn nút “trả tiền lại” có thể gây thu lần hai. Không thông báo hoàn thành công khi hệ thống mới gửi lệnh hoàn.

### 11.2. Sản phẩm đặc tả cần bàn giao

| Sản phẩm | Nội dung tối thiểu |
| :--- | :--- |
| Từ điển danh tính | Phạm vi duy nhất của đơn, lần thử, thao tác, giao dịch nguồn và lần gửi. |
| Bản đồ quan hệ | Số lượng đối tượng ở mỗi phía của quan hệ; trường hợp chưa gán; phân bổ khoản thu và hoàn. |
| Bảng trạng thái | Ý nghĩa, nguồn có thẩm quyền và hành động được phép cho từng nhãn. |
| Bảng chống lặp | Cùng khóa/cùng nội dung, xung đột, khác khóa cùng giao dịch và hai giao dịch thật. |
| Quy tắc số tiền | Cách tổng hợp, phân bổ, làm tròn khi áp dụng, kiểm soát thiếu/thừa và nguồn hoàn. |
| Bảng ngoại lệ | Trạng thái còn mở, người xử lý, bằng chứng cần bổ sung và điều kiện kết thúc. |
| Bộ ca nghiệm thu | Có cả bằng chứng tiền, quyền hàng và lượt ưu đãi, không chỉ số lượng đơn. |

### 11.3. Bộ tiêu chí nghiệm thu tham chiếu

1. Cho trước một đơn có hai lần thử, khi truy vấn lịch sử, phải thấy cả hai và căn cứ tiền của mỗi lần, không chỉ lần mới nhất.
2. Cho trước cùng khóa khởi tạo và cùng nội dung, khi gửi lại, phải nhận cùng lần thử; không thêm yêu cầu thu hay giữ tồn.
3. Cho trước cùng khóa nhưng đổi tiền tệ hoặc số tiền, khi gửi lại, phải nhận kết quả xung đột rõ ràng và không sửa hồ sơ cũ.
4. Cho trước bản tin thành công của một quyền thu chưa thực thu, khi tổng hợp đã thu, không được cộng số tiền giữ hạn mức vào dòng tiền đã thu.
5. Cho trước hai bản tin khác mã gửi cùng tham chiếu khoản thu, khi xử lý cả hai, số đã thu chỉ tăng một lần.
6. Cho trước hai khoản thu thật cùng số tiền, khi đối chiếu, phải giữ hai tham chiếu và nhận diện phần thừa, không gộp theo số tiền.
7. Cho trước một khoản có phạm vi tài khoản khác, khi nhận bản tin, không cập nhật đơn chỉ vì mã đơn hoặc giao dịch cục bộ giống nhau.
8. Cho trước một lần thử đang chưa rõ, khi khách tải lại trang, phải khôi phục/đối chiếu đúng lần đó và hiển thị giới hạn, không tự kết luận thất bại.
9. Cho trước lần thử cũ có khoản thu thật đến sau lần mới, khi xác minh, phải ghi nhận ngoại lệ tiền thừa và không cấp thêm hàng hay mã.
10. Cho trước nghĩa vụ v1 và điều chỉnh hợp lệ v2, khi khoản thu theo v1 đến, phải đối chiếu với quan hệ phiên bản, không sửa số tiền giao dịch để khớp v2.
11. Cho trước đơn có hai nguồn, khi phân bổ, tổng theo nguồn không vượt số đã thu hợp lệ và tổng theo cấu phần không vượt nghĩa vụ tương ứng.
12. Cho trước R1 đang chờ 270.000, khi chưa có kết quả cuối, số hoàn thành công vẫn 0 và hạn mức liên quan không được dùng lặp.
13. Cho trước R1 đã thành công, khi nhận lại bằng chứng của R1, tổng đã hoàn không tăng và lịch sử thu gốc vẫn nguyên.
14. Cho trước đơn dừng do hết giữ bình cuối, khi tiền đến muộn, không chiếm lại quyền của khách khác hoặc tự chuyển thành đã xác nhận.
15. Cho trước một áo trả được hoàn 270.000, khi hoàn thành công, thu ròng đúng nhưng số bán lại vẫn chờ bằng chứng kiểm tra kho, không tăng theo sự kiện tiền.
16. Cho trước nhân viên không có quyền xem giao dịch của cửa hàng khác, khi biết tham chiếu nguồn, vẫn không truy cập được dữ liệu qua tra cứu hoặc bản xuất.

## Lỗi thường gặp và cách sửa

| Cách làm sai | Hệ quả nhìn thấy | Cách sửa cụ thể |
| :--- | :--- | :--- |
| Chỉ lưu mã thanh toán mới nhất ở đầu đơn. | Mất lần thử cũ và không giải thích được khoản thu đến muộn. | Giữ lịch sử lần thử cùng quan hệ thao tác và tham chiếu nguồn. |
| Coi mỗi lần nhận thông báo thành công là một lần thu. | Tổng tiền tăng sau khi nguồn gửi lại. | Nhận diện giao dịch kinh tế và tác động đã áp dụng, không chỉ mã lần gửi. |
| Coi cùng đơn/cùng tiền là một giao dịch. | Khoản thu thật thứ hai bị giấu, khách không được xử lý tiền thừa. | Phân biệt bằng tham chiếu nguồn trong đúng phạm vi và kiểm tra phân bổ. |
| Thấy trang trả tiền đóng là đánh dấu thất bại. | Cho thử mới khi khoản đầu còn có thể thành công. | Tách trạng thái hành trình khỏi kết quả nguồn; đối chiếu khi chưa rõ. |
| Dùng “thành công” cho cả giữ hạn mức và thu. | Giao hàng khi mới có quyền thu hoặc báo khách đã trả sai. | Đặt loại thao tác và số tổng riêng, định nghĩa cửa tiền của đơn. |
| Đổi phương thức bằng cách sửa lần thử cũ. | Mất tham chiếu thẻ vẫn có thể thu, khó phát hiện hai nguồn cùng thành công. | Tạo hành trình/lần thử mới hợp lệ và giữ liên kết với lần cũ. |
| Chạy lại giá hiện tại để quyết định số thẻ nên thu. | Khoản tiền không còn khớp bản khách xác nhận. | Liên kết phiên bản nghĩa vụ; thay đổi qua điều chỉnh có chấp thuận. |
| Giảm khoản thu gốc khi có hoàn. | Mất bằng chứng đã thu và tổng hoàn không đối chiếu được. | Giữ thu gốc, tạo khoản hoàn và liên kết quyền hoàn riêng. |
| Tiền đến muộn tự kích hoạt lại đơn thiếu hàng. | Hai người cùng được hứa món cuối hoặc lượt mã bị trừ lại. | Kiểm quyết định đơn và quyền hàng hiện tại; xử lý tiền độc lập. |
| Hoàn từ bất kỳ khoản thu nào còn đủ hạn mức. | Sai nguồn, sai chủ thể hoặc không truy được quyền hoàn. | Dựa vào phân bổ, nguồn thu gốc, phạm vi quyền hoàn và chính sách đã chốt. |
| Ép khoản thu chưa gán vào đơn gần giống. | Một khách bị coi chưa trả, khách khác bị đánh dấu đã trả. | Giữ hàng đối chiếu và yêu cầu bằng chứng ghép đủ tin cậy. |
| Cho tra cứu bằng mã lần thử mà không kiểm quyền. | Lộ lịch sử giao dịch và dữ liệu đơn. | Kiểm tra quyền theo chủ thể, cửa hàng, đơn và vai trò ở cả phản hồi lẫn bản xuất. |

## Bài thực hành

Các bài dưới đây dùng giả định riêng; không cộng số tiền giữa các bài hoặc với O-2402.

### Bài 1. Ba thông báo nhưng có bao nhiêu tiền?

Đơn X phải trả 480.000 VND, chỉ dùng thẻ. Lần thử A-X tạo thao tác thu C-X. Nguồn gửi D1 báo C-X thành công 480.000, truyền lại D1, rồi gửi D2 cũng báo chính C-X thành công 480.000. Một bản tin D3 báo C-Y thành công 480.000 nhưng chưa tìm được liên kết lần thử; bằng chứng tài khoản xác minh C-Y là khoản thu thật khác C-X.

Yêu cầu:

- Lập bảng các lần gửi, giao dịch và tác động được ghi.
- Nêu số đã thu của tài khoản từ các bằng chứng này và số được phân bổ chắc chắn cho X.
- Có được tự ghép C-Y vào X hoặc bỏ C-Y như bản tin lặp không? Nêu đầu ra cần xử lý.

<details>
<summary>Tự đối chiếu bài 1</summary>

D1 truyền lại không phải giao dịch mới; D2 khác mã gửi nhưng vẫn cùng C-X, nên C-X chỉ đóng góp 480.000 một lần. C-Y là giao dịch thật thứ hai và không được xóa vì trùng số tiền.

Tổng khoản thu thật quan sát được trên tài khoản là 960.000. Phần có liên kết đủ chắc chắn để phân bổ vào X là C-X = 480.000. C-Y = 480.000 phải ở hàng đối chiếu chưa gán, không được tự gọi là tiền thừa của X trước khi xác minh đơn đích.

Bản bàn giao cần giữ ba danh tính D1/D2/D3 cùng lần truyền lại, hai giao dịch C-X/C-Y và trạng thái liên kết của từng giao dịch. X đã được đáp ứng 480.000 theo căn cứ hiện có; xử lý C-Y không được khởi tạo thu X lần nữa hoặc làm lộ dữ liệu cho người không có quyền.

</details>

### Bài 2. Lần cũ chưa rõ và giỏ đã đổi

Khách xác nhận nghĩa vụ v1 của đơn Y là 620.000 VND, tạo A1/K1. A1 đang chưa rõ vì mất phản hồi. Khách đề nghị bỏ một món; hệ thống mới đang hiển thị phương án v2 là 420.000, chưa có chấp thuận thay đổi đơn. Trình duyệt gửi lại K1 nhưng mang số tiền 420.000. Sau đó nguồn báo khoản thu C1 của A1 thành công 620.000.

Yêu cầu:

- Chọn kết quả cho yêu cầu gửi lại K1/420.000.
- Nêu căn cứ để phân loại C1 và điều gì còn thiếu trước khi đổi nghĩa vụ.
- Đặc tả hai đầu ra: khách vẫn giữ v1 và khách được chấp thuận hủy món theo v2.

<details>
<summary>Tự đối chiếu bài 2</summary>

K1 đã ràng buộc v1/620.000; gửi lại 420.000 là xung đột nội dung, không phải lý do ghi đè A1 hoặc tạo giao dịch mới ngầm. C1 liên kết A1 và v1, đúng số tiền gốc; phương án chưa được chấp thuận không tự làm C1 thành sai số tiền.

Nếu khách giữ v1 và đơn còn hợp lệ, phân bổ C1 đáp ứng 620.000 theo v1 sau kiểm tra bằng chứng và cửa đơn. Nếu nhà bán chấp thuận hủy món và nghĩa vụ hiện hành thành 420.000, lưu điều chỉnh giảm 200.000 cùng căn cứ và tạo quyền hoàn phù hợp; C1 vẫn là khoản thu 620.000, không sửa xuống 420.000.

Trước khi kết luận nhánh sau, cần chấp thuận thay đổi, chính sách tiền/ưu đãi/phí, quyền hủy phần hàng và số tiền điều chỉnh cuối. Đề chỉ cho v2 là phương án nên không được báo đã hoàn 200.000 hay đã hủy món ngay. Nếu quyền hoàn 200.000 được duyệt và hoàn thành công, thu ròng mới là 420.000.

</details>

### Bài 3. Hai nguồn và một dòng trả

Đơn Z có một đèn L1 thực trả 360.000, hai cốc L2 thực trả tổng 180.000 và phí giao 20.000; tổng 560.000. Nguồn số dư đã nạp B đã trả 160.000, phân bổ toàn bộ vào L1. Nguồn thẻ C đã thu 400.000, phân bổ L1 200.000, L2 180.000, phí 20.000. Khách trả một cốc, được duyệt hoàn 90.000; phí không hoàn và không xét lại ưu đãi. Lệnh R-C từ khoản C đang chờ. Hệ thống nhận lại thông báo thu C thành công và nhân viên đề nghị tạo lệnh hoàn mới 90.000 vì chưa thấy tiền về khách.

Yêu cầu:

- Tính số thu, hoàn thành công, hoàn đang chờ và thu ròng hiện tại.
- Quyết định với thông báo thu lặp và đề nghị hoàn mới.
- Nêu số cuối nếu R-C thành công và liên kết cần giữ để giải thích tiền hoàn.

<details>
<summary>Tự đối chiếu bài 3</summary>

Đã thu thực tế là 160.000 + 400.000 = 560.000. Khi R-C chưa có kết quả thành công, đã hoàn thực tế là 0, hoàn đang xử lý là 90.000 và thu ròng thực tế vẫn 560.000. Có thể hiện dự kiến còn giữ 470.000 sau hoàn nhưng không đánh đồng với kết quả đã hoàn.

Thông báo thu C lặp không tăng số đã thu. Không tạo lệnh hoàn độc lập mới trong khi R-C chưa rõ/chưa kết thúc vì có thể dùng cùng quyền hoàn hai lần. Trước hết tra cứu/phục hồi R-C và giữ hạn mức tương ứng; nếu có thất bại cuối đã xác minh, lần thử thay thế vẫn phải liên kết một nghĩa vụ 90.000 và kiểm soát tổng tác động.

Khi R-C thành công, đã hoàn là 90.000, thu ròng là 470.000. Khoản thẻ C vẫn ghi 400.000; sổ hoàn ghi R-C 90.000. Liên kết gồm đơn Z, L2 một cốc, quyền hoàn 90.000, khoản thu C và phân bổ gốc; không hoàn từ B vì trong giả định B chỉ trả L1. Kiểm tra thêm 360.000 + 90.000 hàng còn giữ + 20.000 phí = 470.000.

</details>

### Bài 4. Bàn giao ca hai lần thử cùng thu thành công

Đơn W v1 có hai áo, mỗi áo thực trả 240.000, một túi thực trả 160.000 và phí 20.000; tổng 660.000. A1 gửi thu nhưng nhà bán chưa rõ kết quả. Theo chính sách rủi ro riêng, nhà bán vẫn cho A2 sau một cảnh báo và xác nhận lại của khách. Cả C1 của A1 và C2 của A2 đều được nguồn xác minh thành công 660.000. Đơn chỉ có một quyền giữ hai áo và một túi, một lượt dùng ưu đãi, sau đó giao đủ. Nhà bán chọn C2 làm khoản phân bổ chính và quyết định hoàn đủ khoản thừa C1. Về sau khách trả một áo và được duyệt hoàn 240.000 từ C2. Cả hai khoản hoàn đều thành công; thông báo của C2 và khoản hoàn áo đều có bản lặp.

Yêu cầu:

- Lập bảng lần thử–khoản thu–phân bổ–hoàn cho toàn bộ tình huống.
- Tính tổng đã thu, tổng đã hoàn và thu ròng cuối, đối chiếu hàng còn giữ và phí.
- Viết bốn tiêu chí nghiệm thu bao phủ tiền thật thứ hai, thông báo lặp, quyền hàng/lượt mã và truy vết hoàn áo.
- Nếu khoản hoàn thừa C1 vẫn đang chờ thì số thực tế và thông tin phải báo khác thế nào?

<details>
<summary>Tự đối chiếu bài 4</summary>

| Hồ sơ | Khoản thu thật | Phân bổ vào nghĩa vụ | Hoàn thành công trong kết quả cuối |
| :--- | ---: | ---: | ---: |
| A1/C1 | 660.000 | 0, tiền thừa đã xác định | 660.000, nghĩa vụ hoàn khoản thừa. |
| A2/C2 | 660.000 | 660.000 cho hai áo, túi và phí | 240.000 cho một áo trả. |
| Tổng | 1.320.000 | 660.000 theo căn cứ đã chọn | 900.000. |

Thu ròng cuối là 1.320.000 − 900.000 = 420.000. Khách giữ một áo 240.000 + túi 160.000 + phí 20.000 = 420.000. C1 không phải bản tin lặp của C2; hai khoản thu đều phải hiện trong lịch sử.

Bốn tiêu chí mẫu:

1. Cho trước C1 và C2 có tham chiếu khác nhau trong cùng nguồn/tài khoản, khi cả hai thành công, ghi nhận 1.320.000 tiền thu nhưng chỉ phân bổ 660.000 vào nghĩa vụ; 660.000 còn lại có trạng thái thừa và quyền xử lý riêng.
2. Cho trước bản tin lặp C2 và hoàn áo, khi tiếp nhận, tổng thu/hoàn không tăng; hồ sơ vẫn lưu căn cứ và kết quả đã áp dụng.
3. Cho trước hai lần thử cho cùng W, khi đủ tiền, không tạo thêm đơn, quyền giữ hoặc lượt dùng ưu đãi; hai áo và một túi chỉ được cấp theo một cam kết bán.
4. Cho trước quyền hoàn áo 240.000, khi R-ÁO thành công, phải truy về C2, dòng áo và lượng một; không dùng nghĩa vụ hoàn thừa C1 để giải thích cùng tác động.

Nếu chỉ hoàn áo 240.000 đã thành công còn hoàn C1 chờ, tổng thu vẫn 1.320.000, hoàn thành công 240.000 và thu ròng thực tế là 1.080.000; 660.000 là hoàn đang xử lý. Mức 420.000 chỉ là kết quả dự kiến sau khi xử lý xong khoản thừa, chưa được trình bày như số tiền cửa hàng thực tế còn giữ ở thời điểm chờ.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao một đơn có ba lần thử không đủ để kết luận có ba khoản thu?
2. Khóa nhận diện lần gửi và khóa nhận diện giao dịch nguồn giải quyết hai lớp trùng khác nhau như thế nào?
3. Vì sao liên kết A2 với đơn O-2402 vẫn chưa đủ để quyết định nguồn hoàn cho một áo?
4. Lần thử đã mang nhãn kết thúc không thu nhưng về sau có bằng chứng tiền thật thì cần giữ điều gì và không được làm điều gì?
5. Vì sao thu ròng sau trả hàng thấp hơn tổng gốc không mặc nhiên có nghĩa khách còn nợ?
6. Có `attempt_id` hoặc tham chiếu nguồn đúng có đủ để được xem kết quả hay áp dụng tác động tiền vào đơn không?

<details>
<summary>Đáp án gợi ý câu hỏi tự kiểm tra 1–6</summary>

1. Lần thử mô tả hành trình; có lần chưa tới nguồn, có lần không thu được và có lần chỉ giữ hạn mức. Phải đếm các thao tác thu thành công đã xác minh theo danh tính giao dịch, không đếm hành trình hoặc số lần bấm.
2. Khóa lần gửi nhận ra bản truyền lại cùng thông báo. Khóa giao dịch trong đúng nhà cung cấp/tài khoản/môi trường nhận ra hai thông báo khác mã vẫn nói về cùng một khoản tiền; ngược lại, hai giao dịch thật khác nhau không được gộp chỉ vì cùng số tiền.
3. Liên kết lần thử cho biết hành trình nguồn, chưa cho biết tiền đã được phân bổ vào cấu phần nào. Cần phân bổ thu, dòng và lượng trả, quyền hoàn cùng chính sách nguồn hoàn; trong ca chính áo thuộc phần C2 còn BC1 chỉ trả L2.
4. Giữ cả kết luận cũ, bằng chứng mới, giao dịch nguồn và quyết định đối chiếu có thẩm quyền. Không xóa tiền thật, sửa lịch sử cho đẹp hoặc tự tạo thêm đơn; nếu nghĩa vụ đã đủ thì xử lý phần thừa với nghĩa vụ hoàn riêng.
5. Trả/hủy được chấp thuận có thể làm giảm nghĩa vụ hiện hành hoặc phát sinh quyền hoàn. Phải đối chiếu đúng phiên bản nghĩa vụ và phân bổ liên quan; lấy thu ròng so với tổng gốc sẽ đòi lại khoản khách đã được quyền hoàn.
6. Không. Mã giúp tra cứu danh tính, không phải quyền truy cập hay bằng chứng kết quả đầy đủ. Cần kiểm tra chủ thể, cửa hàng, đơn, tài khoản/môi trường, loại thao tác, tiền tệ, số tiền và tác động đã áp dụng trước khi hiển thị hoặc cập nhật.

</details>

## Checklist nghiệm thu

- [ ] Phân biệt được đơn, phiên bản nghĩa vụ, phần thanh toán, lần thử, thao tác nguồn và lần gửi bằng các quan hệ tra ngược rõ ràng.
- [ ] Mỗi lần thử chỉ rõ đơn đích, phiên bản nghĩa vụ, số tiền, tiền tệ và nguồn dự định; thay đổi có căn cứ không ghi đè lịch sử.
- [ ] Khóa tham chiếu nguồn gồm đúng phạm vi nhà cung cấp, tài khoản và môi trường; mã trùng ở nơi khác không cập nhật nhầm đơn.
- [ ] Cùng khóa khởi tạo và cùng dữ kiện trả cùng lần thử; nội dung khác trả xung đột mà không tạo thêm thao tác thu.
- [ ] Bằng chứng lặp cùng giao dịch chỉ cộng tiền một lần; hai giao dịch thật cùng số tiền được giữ riêng và đối chiếu phần thừa.
- [ ] Giữ hạn mức, thu thành công, hủy quyền thu và hoàn thành công có loại tác động và số tổng riêng.
- [ ] Tổng phân bổ từng nguồn không vượt khoản thu hợp lệ, và từng cấu phần nghĩa vụ không bị đáp ứng hai lần.
- [ ] Mất phản hồi hoặc đóng trang không tự thành thất bại; có đường khôi phục đúng lần thử và người chịu trách nhiệm đối chiếu.
- [ ] Hoàn một phần truy được quyền hoàn, dòng/lượng, khoản thu và phân bổ gốc; khoản đang chờ không bị tạo lại bằng danh tính mới.
- [ ] Thu muộn sau khi đơn dừng không tự hồi sinh cam kết hoặc chiếm lại hàng cuối/lượt mã đã thuộc khách khác.
- [ ] Ca O-2402 đối chiếu thu 750.000, hoàn 270.000, ròng 480.000; nhánh thu thừa được tính riêng và chưa hoàn không báo đã về khách.
- [ ] Tra cứu, log và bản xuất kiểm quyền theo vai trò/phạm vi, không chứa số thẻ đầy đủ, thông tin xác thực hay dữ liệu nguồn bí mật không cần thiết.

## 12. Cách dùng mô hình khi nhận một yêu cầu mới

Khi có một yêu cầu “thêm phương thức trả tiền” hoặc “cho khách trả lại”, hãy bắt đầu từ một câu chuyện tiền cụ thể chứ không từ tên trường. Chọn đúng đơn và bản nghĩa vụ, viết ra lần thử nào được tạo, thao tác nào có thể xảy ra, bằng chứng nào xác nhận và tổng nào được thay đổi.

Sau đó thử bốn phép đối chiếu:

- **Theo danh tính:** lần truyền lại có tạo thêm lần thử hoặc thao tác sai không; hai giao dịch thật có bị gộp nhầm không?
- **Theo số tiền:** tổng từng nguồn, từng phân bổ, từng quyền hoàn có bảo toàn đúng phạm vi và tiền tệ không?
- **Theo cam kết:** tiền đến có đang tác động vào đúng đơn còn hiệu lực và đúng quyền hàng/ưu đãi hay không?
- **Theo bằng chứng:** khi mất phản hồi hoặc nhận thông tin mâu thuẫn, ai quyết định, dựa vào gì và phần nào phải giữ ở trạng thái chưa rõ?

Một bản thiết kế tốt giải thích được cả “khách đã thử mấy lần” lẫn “thực sự đã thu mấy khoản”. Hai câu hỏi này liên quan nhưng không đồng nghĩa. Giữ rõ đường liên kết giữa chúng giúp nhà bán xử lý thu trùng, thu muộn và hoàn một phần mà không sửa mất lịch sử hoặc tạo thêm hàng và quyền lợi ngoài cam kết.

## Tài liệu tham khảo

1. [Stripe API — Payment Intents](https://docs.stripe.com/api/payment_intents): Tra quan hệ giữa đối tượng theo dõi thanh toán, lịch sử lần thử, trạng thái và khoản thu; dùng để lập bản ánh xạ, không đồng nhất máy móc mô hình nhà bán với tên đối tượng của nguồn.
2. [Stripe API — Idempotent requests](https://docs.stripe.com/api/idempotent_requests): Tra ràng buộc yêu cầu gửi lại và nội dung khóa chống lặp; đối chiếu đúng phiên bản API, không lấy thời hạn lưu khóa của nguồn thay lịch sử đối chiếu tiền của nhà bán.
3. [Stripe — Refund and cancel payments](https://docs.stripe.com/refunds): Tra hoàn một phần, liên kết về khoản thu và các kết quả hoàn để phân biệt nghĩa vụ hoàn với tiền đã hoàn; chính sách phân bổ nguồn và hoàn phí trong bài vẫn là giả định của ca.
