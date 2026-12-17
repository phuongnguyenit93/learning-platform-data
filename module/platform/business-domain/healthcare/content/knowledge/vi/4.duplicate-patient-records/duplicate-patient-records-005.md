# Kiểm tra lượt khám, chỉ định, kết quả và công nợ trước khi gộp

> **Trọng tâm bài học:** kiểm kê và đối chiếu các lượt khám, chỉ định, phiên bản kết quả và nghĩa vụ viện phí của cả hai hồ sơ trước khi gộp danh tính. **Nguyên tắc cốt lõi:** thống nhất người bệnh không đồng nghĩa nhập các giao dịch thành một; phải giữ mã nghiệp vụ, lịch sử và từng bên chịu phí, đồng thời không tự mở rộng quyền truy cập.

## Mục tiêu học tập

- Phân biệt gộp danh tính người bệnh với xử lý lịch hẹn, lượt khám hoặc chỉ định bị tạo trùng.
- Lập phiếu kiểm kê theo mã đối tượng, quan hệ cha–con, trạng thái, phiên bản và hệ thống sở hữu dữ liệu.
- Tính riêng khoản người bệnh còn phải trả, khoản bảo hiểm còn phải trả và tiền chờ hoàn từ bảng phân bổ viện phí.
- Thiết kế điều kiện cho phép, hoãn hoặc dừng gộp khi có kết quả điều chỉnh, lịch trùng hoặc tích hợp chưa xác nhận.
- Kiểm chứng gửi lại yêu cầu, dữ liệu phát sinh đồng thời và giới hạn quyền bằng bằng chứng trước–sau gộp.

## 1. Gộp đúng người chưa có nghĩa là gộp được ngay

Hai mã hồ sơ đã được xác nhận thuộc cùng một người vẫn có thể mang các dữ liệu cần được xử lý khác nhau: hai lượt khám hợp lệ, một chỉ định đang chờ thực hiện, một kết quả đã được điều chỉnh, một dịch vụ đã hủy nhưng chưa hoàn tiền hoặc một khoản bảo hiểm chưa thanh toán. Nếu chỉ chuyển toàn bộ dữ liệu sang một mã rồi đóng mã còn lại, cơ sở có thể làm mất liên kết nghiệp vụ, hiển thị sai kết quả hoặc tính lại viện phí không đúng.

Bài học này tập trung vào **kiểm tra các đối tượng phụ thuộc trước khi gộp hồ sơ người bệnh**. Việc xác minh hai hồ sơ có cùng chủ thể hay không là điều kiện đầu vào, không phải kết luận được suy ra từ việc trùng tên, cùng ngày sinh hay có viện phí giống nhau. Khi bằng chứng định danh còn mâu thuẫn, dừng xử lý gộp và chuyển người có thẩm quyền xác minh.

Trong bài, “gộp” được hiểu là tạo một danh tính hồ sơ đang hoạt động thống nhất và giữ ánh xạ từ các mã nguồn. Không mặc định xóa bản ghi nguồn, nhập hai lượt khám thành một lượt, hủy chỉ định trùng tên hay bù trừ công nợ. Cách lưu vật lý có thể khác nhau giữa các hệ thống, nhưng phải bảo toàn lịch sử và quan hệ nghiệp vụ.

**Phạm vi:** vận hành cơ sở y tế, kiểm soát dữ liệu, viện phí và quyền truy cập. Bài không hướng dẫn chẩn đoán, lựa chọn dịch vụ y khoa, sử dụng thuốc hoặc điều trị. Mọi tên, mã, số tiền và tình huống bên dưới đều giả lập; các trạng thái và cách phân bổ viện phí là quy ước học tập, cần thay bằng chính sách được cơ sở phê duyệt khi triển khai.

## 2. Nhận diện đúng đối tượng cần kiểm tra

| Đối tượng | Ý nghĩa trong quy trình | Điều phải giữ khi gộp hồ sơ |
|---|---|---|
| Hồ sơ người bệnh | Danh tính quản lý người được phục vụ, có mã nội bộ và các định danh liên quan | Mã nguồn, bằng chứng xác minh, ánh xạ sang hồ sơ đích và lịch sử thay đổi |
| Lịch hẹn | Dự kiến cung cấp dịch vụ tại thời điểm, địa điểm hoặc tài nguyên nhất định | Mã hẹn, trạng thái xác nhận/hủy, tài nguyên và thông báo đã gửi |
| Lượt khám | Một lần tiếp nhận, phục vụ thực tế theo quy trình của cơ sở | Mã lượt, thời gian, đơn vị tiếp nhận, trạng thái và toàn bộ tài liệu của lượt |
| Chỉ định | Yêu cầu thực hiện một dịch vụ hoặc cấp phát theo quy trình có thẩm quyền | Mã chỉ định, lượt phát sinh, người tạo, trạng thái, mã hệ thống thực hiện |
| Kết quả | Tài liệu hoặc dữ liệu trả về từ một chỉ định | Mã kết quả, chỉ định cha, phiên bản, người duyệt/ký và quan hệ thay thế |
| Chứng từ viện phí | Khoản ghi nhận phải thu, khoản điều chỉnh, thu tiền, hoàn tiền, phân bổ bên chi trả | Mã chứng từ, nguồn phát sinh, trạng thái ghi sổ, các liên kết thanh toán và điều chỉnh |

Một mô hình quan hệ phục vụ kiểm tra có thể biểu diễn như sau:

```mermaid
flowchart LR
    S["Hồ sơ nguồn"] -->|Ánh xạ danh tính| D["Hồ sơ đích đang hoạt động"]
    S --> H["Lịch hẹn"]
    S --> L["Lượt khám giữ nguyên mã"]
    H -->|Có thể phát sinh| L
    L --> C["Chỉ định"]
    C --> K["Kết quả và các phiên bản"]
    L --> V["Khoản dịch vụ"]
    V --> P["Phân bổ từng bên chịu phí"]
    S --> T["Chứng từ thu hoặc hoàn"]
    T -->|Phân bổ thanh toán| P
```

Sơ đồ là mô hình kiểm tra, không yêu cầu mọi hệ thống phải có cùng cấu trúc bảng. Một lịch hẹn không nhất thiết đã có lượt khám; một lượt khám có thể phát sinh không qua đặt hẹn. Một chỉ định có thể có nhiều kết quả thành phần và nhiều phiên bản. Một khoản thu có thể được phân bổ cho nhiều dòng dịch vụ, nên không được đối chiếu chỉ bằng tổng thu của hồ sơ.

**Ba nhầm lẫn cần loại bỏ:**

- Hai hồ sơ trùng người không làm hai lượt khám hợp lệ trở thành lượt khám trùng.
- Hai chỉ định cùng tên dịch vụ chưa chắc trùng giao dịch; cần xem mã, thời điểm, trạng thái thực hiện và quan hệ với lượt khám.
- Hai dòng kết quả có cùng mã dịch vụ chưa chắc là bản sao; chúng có thể là kết quả thành phần, kết quả của hai chỉ định khác nhau hoặc các phiên bản điều chỉnh.

## 3. Lập ảnh chụp kiểm kê trước khi thay đổi

Không bắt đầu bằng câu hỏi “chuyển sang mã nào?”. Trước hết phải biết **đang có những gì, nằm ở đâu và ai còn có thể làm thay đổi chúng**.

### 3.1. Phạm vi của phiếu kiểm tra

Phiếu kiểm tra tối thiểu cần chứa:

- Mã hồ sơ nguồn và đích dự kiến; số phiếu gộp; lý do; người đề nghị; người phê duyệt.
- Tham chiếu đến bằng chứng xác minh danh tính, thay vì sao chép giấy tờ nhạy cảm vào mọi màn hình.
- Thời điểm chốt kiểm kê và phiên bản dữ liệu hoặc dấu hiệu thay đổi gần nhất.
- Danh sách lượt khám, lịch hẹn, chỉ định, kết quả và chứng từ của **cả hai hồ sơ**.
- Hệ thống sở hữu từng dữ liệu: tiếp nhận, quản lý xét nghiệm, chẩn đoán hình ảnh, cấp phát thuốc, viện phí, cổng người bệnh, đối tác bảo hiểm nếu có.
- Đối tượng chưa hoàn tất, xung đột, người chịu trách nhiệm xử lý và bằng chứng đã giải quyết.
- Quyết định cho phép gộp, cho phép có điều kiện hay chưa cho phép; điều kiện cần kiểm tra lại trước khi thực hiện.

Số đếm giúp phát hiện mất dữ liệu, nhưng không thay thế danh sách mã. “Có 3 kết quả” không chứng minh đó là đúng 3 kết quả trước khi gộp. Đối chiếu cần dựa trên tập mã, mã phiên bản, trạng thái và quan hệ cha–con.

### 3.2. Các nguồn cần đối chiếu

Không chỉ đọc màn hình hồ sơ trung tâm. Một chỉ định trên hệ thống tiếp nhận có thể còn ở trạng thái chờ trong khi đơn vị thực hiện đã hoàn tất nhưng chưa gửi xác nhận về. Một kết quả đã ký có thể chưa đồng bộ lên cổng người bệnh. Một hóa đơn thể hiện chưa thu có thể đã có giao dịch thanh toán đang chờ đối soát.

Đối với mỗi tích hợp, xác định nguồn nào quyết định trạng thái nghiệp vụ, nguồn nào chỉ là bản sao hiển thị, độ trễ chấp nhận được và cách nhận diện thông điệp đang chờ. Nếu không có đủ quyền kiểm tra, đề nghị người phụ trách xác nhận phần dữ liệu đó; không xem “không nhìn thấy” là “không tồn tại”.

## 4. Kiểm tra lịch hẹn và lượt khám

### 4.1. Lịch hẹn trùng phải được xử lý riêng

Hai hồ sơ có thể cùng đặt một khung giờ. Sau khi xác nhận cùng người, hệ thống nên đưa hai lịch hẹn vào danh sách cần xử lý, không âm thầm xóa một lịch. Cần kiểm tra mã hẹn, cơ sở, tài nguyên, loại lịch, trạng thái, tiền đặt trước và việc đã gửi thông báo hay chưa.

Nếu người phụ trách quyết định hủy một lịch, thao tác hủy phải có lý do và xử lý các hệ quả tương ứng: trả chỗ, điều chỉnh tiền đặt trước theo chính sách và cập nhật thông báo. Gộp hồ sơ chỉ thay đổi danh tính liên kết; việc hủy lịch là một quyết định nghiệp vụ riêng.

### 4.2. Với mỗi lượt khám, kiểm tra theo mã lượt

| Nội dung | Câu hỏi cần trả lời | Rủi ro nếu bỏ qua |
|---|---|---|
| Nguồn hình thành | Lượt được tạo bởi tiếp nhận thực tế, nhập từ hệ thống khác hay lỗi gửi lặp? | Đóng nhầm một lượt thật hoặc giữ lại một bản giao dịch bị nhân đôi |
| Trạng thái | Đang tiếp nhận, đang phục vụ, hoàn tất hay đã hủy? | Dữ liệu tiếp tục ghi vào mã hồ sơ cũ trong lúc gộp |
| Nhận diện | Người thực tế được tiếp nhận có đúng là người đã xác minh không? | Chuyển nhầm dữ liệu của người khác dù hai hồ sơ có thông tin gần giống |
| Tài liệu liên quan | Biểu mẫu, chỉ định, kết quả, cấp phát và viện phí đang gắn với mã lượt nào? | Kết quả hoặc công nợ bị rời khỏi lượt gốc |
| Đơn vị và bối cảnh | Hai lượt có cùng cơ sở, thời điểm và nguồn giao dịch không? | Kết luận trùng chỉ vì cùng ngày hoặc cùng loại dịch vụ |
| Quy trình chưa xong | Có bàn giao, dịch vụ hay thanh toán đang xử lý không? | Chặn vận hành hoặc tạo thêm bản ghi trong trạng thái chuyển tiếp |

Hai lượt đang mở không nhất thiết cấm gộp trong mọi sản phẩm. Tuy nhiên, phải có cơ chế bảo đảm người dùng đang phục vụ biết mã hiện hành và các ghi nhận mới không đi vào danh tính đã đóng. Nếu hệ thống không kiểm soát được việc đó, cần hoãn đến cửa sổ phù hợp hoặc tạm khóa có phạm vi theo quy trình cơ sở. Không tự ngắt hoạt động chăm sóc để hoàn thành một thao tác dữ liệu.

Nếu nghi một lượt bị tạo lặp, phân loại rõ: **gộp danh tính người bệnh** và **xử lý giao dịch lượt khám trùng** là hai việc. Đóng lượt trùng có thể tác động tới chứng từ, hàng đợi và quyền lợi; phải có quyết định riêng của bộ phận chịu trách nhiệm.

## 5. Kiểm tra chỉ định và trạng thái thực hiện

Danh sách chỉ định trước gộp cần đủ mã chỉ định, mã lượt, mã dịch vụ, người tạo, thời điểm, trạng thái, đơn vị thực hiện, mã giao dịch bên ngoài và liên kết khoản phí. Với quy trình có bệnh phẩm hoặc phiếu thực hiện, cần giữ liên kết mã bệnh phẩm/phiếu đó, không thay bằng việc khớp tên người bệnh sau gộp.

### 5.1. Phân nhóm để quyết định cách xử lý

| Nhóm chỉ định | Điều cần xác nhận trước gộp | Không được suy ra tự động |
|---|---|---|
| Mới tạo, chưa tiếp nhận | Hệ thống nhận có biết mã hồ sơ đích và mã chỉ định gốc không? | Gửi lại là cách an toàn để cập nhật tên/mã người bệnh |
| Đã tiếp nhận, đang thực hiện | Đơn vị thực hiện có đang dùng nhãn, phiếu hoặc mã giao dịch nguồn không? Có cơ chế ánh xạ không? | Được đổi mã chỉ định để “đồng bộ cho đẹp” |
| Đã hoàn tất | Đủ kết quả hoặc xác nhận hoàn tất; quan hệ với lượt khám và viện phí đúng | Có thể bỏ chỉ định chỉ vì một hồ sơ khác cũng có dịch vụ đó |
| Đã hủy | Có lý do, thẩm quyền, trạng thái thực hiện thực tế và điều chỉnh tài chính tương ứng | Hủy dịch vụ đồng nghĩa đã hoàn tiền hoặc đã thu hồi mọi chứng từ |
| Đã cấp phát | Có chứng từ xuất, xác nhận bàn giao và điều chỉnh nếu có | Gộp hồ sơ là lý do phát lại hoặc ghi nhận trả thuốc |

Một danh sách có hai chỉ định cùng tên chỉ tạo ra **cảnh báo cần đối chiếu**, không đủ cơ sở để hệ thống tự chọn một bản giữ lại. Ngay cả khi mã giao dịch nguồn giống nhau, vẫn cần xác minh nguồn sở hữu và cách xử lý gửi lặp của tích hợp.

### 5.2. Tránh tạo dịch vụ hoặc cấp phát lặp do đồng bộ

Ví dụ, chỉ định `CD-401-02` đã được đơn vị thực hiện nhận dưới hồ sơ `HS-0104`. Khi gộp sang hồ sơ đích, tích hợp cần cập nhật liên kết danh tính hoặc sử dụng ánh xạ mã theo thiết kế. Không phát sinh một yêu cầu thực hiện mới chỉ vì mã người bệnh đổi. Thông điệp cập nhật danh tính phải phân biệt được với thông điệp tạo mới dịch vụ.

Tương tự, bản ghi cấp phát đã xác nhận phải tiếp tục tham chiếu đúng lượt và chứng từ xuất gốc. Gộp hồ sơ không làm thay đổi số lượng đã xuất, số lượng đã nhận hay trách nhiệm của người xác nhận bàn giao. Mọi trả lại hoặc điều chỉnh kho, nếu cần, đi qua quy trình riêng.

## 6. Kiểm tra kết quả và lịch sử điều chỉnh

Kết quả là vùng cần kiểm tra cả **danh tính, cấu trúc và phiên bản**. Danh sách chỉ có tiêu đề kết quả không đủ để chứng minh tính toàn vẹn.

### 6.1. Các điểm đối chiếu bắt buộc trong mô hình bài học

1. Mỗi kết quả gắn với đúng chỉ định và lượt khám, không chỉ gắn với hồ sơ người bệnh.
2. Tình trạng đang soạn, chờ duyệt, đã duyệt/ký, bị thu hồi hoặc được thay thế được giữ đúng theo mô hình của hệ thống nguồn.
3. Nếu có điều chỉnh, tìm được phiên bản trước, phiên bản hiện hành, quan hệ thay thế, lý do, thời điểm và người có thẩm quyền thực hiện.
4. Tệp đính kèm, mã lưu trữ hình ảnh hoặc tài liệu liên quan vẫn mở được qua quyền truy cập phù hợp.
5. Cổng người bệnh và các bản sao liên quan hiển thị đúng phiên bản được phép cung cấp.
6. Việc gộp không tự sửa nội dung, đổi người ký hoặc tạo lại chữ ký trên kết quả đã xác nhận.

“Đã có kết quả” và “kết quả hiện hành đã được phát hành đúng” là hai điều khác nhau. Nếu hệ thống nguồn đã có bản điều chỉnh `v2` nhưng cổng người bệnh còn công khai `v1` như bản mới nhất, đây là xung đột cần xử lý. Không làm cho lỗi biến mất bằng cách chỉ chuyển cả hai tệp vào hồ sơ đích.

### 6.2. Ví dụ lưu vết đúng

Kết quả `KQ-401-02` của chỉ định `CD-401-02` có `v1` và `v2`. `v2` được người có thẩm quyền xác nhận, ghi lý do điều chỉnh hành chính và thay thế `v1`. Khi gộp:

- Giữ mã kết quả, hai phiên bản và liên kết thay thế; không biến thành hai kết quả độc lập.
- Màn hình thông thường chỉ rõ bản hiện hành; người có quyền xem lịch sử vẫn truy được bản cũ.
- Sự kiện gộp có dấu vết riêng, không được ghi như một lần điều chỉnh nội dung kết quả.
- Nếu tài liệu đã ký chứa mã hồ sơ nguồn, bảo toàn bản gốc và hiển thị liên kết danh tính/ghi chú hành chính theo quy trình được duyệt. Không âm thầm sửa tệp đã ký.

Nếu phát hiện kết quả có khả năng thuộc một người khác, dừng gộp phần liên quan và chuyển xử lý sự cố danh tính. Người làm gộp không được tự xác định chủ thể dựa vào nội dung chuyên môn y khoa.

## 7. Kiểm tra công nợ theo dòng dịch vụ và từng bên chịu phí

### 7.1. Tách bốn lớp tài chính

Trước gộp cần tách rõ:

- **Khoản dịch vụ được ghi nhận:** giá trị ban đầu, khoản hủy/điều chỉnh và giá trị còn hiệu lực.
- **Phân bổ trách nhiệm:** phần người bệnh, bên bảo hiểm, bên bảo lãnh hoặc nguồn hỗ trợ được duyệt chịu theo quy trình áp dụng.
- **Dòng tiền:** đã thu từ ai, đã hoàn cho ai, giao dịch nào đang chờ xác nhận.
- **Phân bổ thanh toán:** tiền nào đã được áp dụng vào khoản phải thu nào; tiền nào còn là đặt trước hoặc khoản chờ hoàn.

Không đồng nhất “đã gửi yêu cầu bảo hiểm” với “bảo hiểm đã chấp nhận”, cũng không đồng nhất “đã chấp nhận” với “đã nhận tiền”. Nếu mức chi trả mới là dự kiến, phải giữ nhãn dự kiến, không chốt số người bệnh phải trả chỉ vì hồ sơ đã được gộp.

### 7.2. Công nợ không chỉ là một số tổng trên người bệnh

Phiếu đối chiếu cần có mã lượt, mã dịch vụ, bên chịu phí, giá trị hiệu lực, số thu đã phân bổ, số còn phải thu, khoản phải hoàn và trạng thái đối soát. Bảo hiểm có thể là bên nợ riêng; khoản hỗ trợ có thể là giảm trừ được duyệt chứ không phải khoản phải thu từ cơ sở. Phải định nghĩa rõ để không tạo công nợ giả.

Không đưa nghĩa vụ của hai người khác nhau vào cùng hồ sơ chỉ vì một người trả tiền cho cả hai. Danh tính người bệnh và danh tính người thanh toán là hai vai trò khác nhau. Không tự đổi người nhận hoàn tiền sang hồ sơ đích nếu chứng từ gốc chỉ định bên nhận khác.

### 7.3. Dịch vụ đã thu tiền nhưng sau đó bị hủy

Một dịch vụ hủy hợp lệ cần ít nhất hai dòng trạng thái độc lập:

- Trạng thái cung cấp dịch vụ và khoản phí đã được điều chỉnh hay chưa.
- Trạng thái tiền đã thu: chờ hoàn, đã hoàn, hoặc được chuyển phân bổ sau một quyết định được phép.

Nếu khoản thu đã ghi nhận, không xóa phiếu thu để làm số dư trở về không. Cần giữ chứng từ gốc và chứng từ điều chỉnh/hoàn liên quan, theo loại chứng từ và chính sách của cơ sở. Gộp hồ sơ không tự phê duyệt hoàn tiền, không tự bù trừ và không thay thế việc điều chỉnh hóa đơn khi có yêu cầu áp dụng.

Đặc biệt, người bệnh có thể **vừa nợ một khoản vừa có một khoản chờ hoàn**. Một số thuần âm hoặc bằng không có thể che mất cả hai việc đang tồn đọng.

## 8. Sản phẩm mẫu: một người, hai hồ sơ, hai lượt khám

### 8.1. Dữ kiện

Toàn bộ tình huống là dữ liệu tổng hợp. Người bệnh giả lập **Trần Minh Hải**, sinh ngày **14/08/1987**, có mã định danh học tập `DG-NB-0027`. Bộ phận có thẩm quyền đã xác minh `HS-0104` và `HS-0829` thuộc cùng một người. Chọn `HS-0104` làm hồ sơ đích theo quy tắc của cơ sở giả lập; không chọn chỉ vì mã nhỏ hơn.

Thời điểm kiểm kê: **18/06/2027 lúc 09:00**. Hệ thống giả lập không có thuế, phí thanh toán, chênh lệch làm tròn hay khoản nào khác ngoài bảng. Đơn vị tiền: **VND**.

| Đối tượng | Hồ sơ nguồn | Dữ kiện trước gộp |
|---|---|---|
| `LK-401` | `HS-0104` | Tiếp nhận ngày 16/06/2027; đã hoàn tất phục vụ; còn việc thu và hoàn tiền |
| `LK-402` | `HS-0829` | Tiếp nhận ngày 17/06/2027; giao dịch hợp lệ riêng, đã cấp phát theo chứng từ `XP-402-01` và thanh toán đủ |
| `LH-701`, `LH-702` | Mỗi hồ sơ có một lịch | Cùng khung 20/06/2027 lúc 08:30, cùng cơ sở và tài nguyên; chưa tiếp nhận, chưa thu đặt trước; cần nhân viên xác nhận lịch giữ lại |
| `CD-401-02` | Thuộc `LK-401` | Đã hoàn tất; có kết quả `KQ-401-02` với `v1` bị thay thế bởi `v2` |
| Cổng người bệnh | Liên kết hồ sơ nguồn | Đang hiển thị `v1` như bản mới nhất, trong khi hệ thống sở hữu kết quả đã xác nhận `v2` |
| Yêu cầu bảo hiểm `BH-401` | Thuộc `LK-401` | Chấp nhận chi trả 200.000, chưa thanh toán; không có yêu cầu bảo hiểm khác cho các dòng này |

Bảng viện phí đã ghi nhận việc hủy dịch vụ `DV-401-03` bằng chứng từ điều chỉnh liên kết với khoản phí gốc. Chưa hoàn tiền cho khoản này.

| Dòng dịch vụ | Lượt | Giá trị ban đầu | Giá trị còn hiệu lực | Người bệnh chịu | Bảo hiểm chịu | Giảm trừ cơ sở đã duyệt | Thu người bệnh đã phân bổ cho dòng còn hiệu lực | Tiền giữ chờ hoàn |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| `DV-401-01` | `LK-401` | 200.000 | 200.000 | 100.000 | 100.000 | 0 | 100.000 | 0 |
| `DV-401-02` | `LK-401` | 300.000 | 300.000 | 150.000 | 100.000 | 50.000 | 100.000 | 0 |
| `DV-401-03`, đã hủy | `LK-401` | 150.000 | 0 | 0 | 0 | 0 | 0 | 150.000 |
| `DV-402-01`, đã cấp phát | `LK-402` | 120.000 | 120.000 | 120.000 | 0 | 0 | 120.000 | 0 |
| **Tổng** | | **770.000** | **620.000** | **370.000** | **200.000** | **50.000** | **320.000** | **150.000** |

Người bệnh đã nộp tổng cộng **470.000**: 350.000 cho `LK-401` và 120.000 cho `LK-402`. Trong khoản 350.000 của `LK-401`, có 150.000 gắn với dịch vụ đã hủy và 200.000 đã phân bổ vào hai dòng còn hiệu lực. Chưa phát sinh khoản hoàn hoặc khoản thu bổ sung. Khoản giảm trừ 50.000 là ưu đãi cơ sở đã phê duyệt, **không phải** khoản bảo hiểm còn nợ và **không phải** khoản thu từ chính cơ sở.

### 8.2. Năm quyết định cần lập trong sản phẩm

Trước khi xem phần tự đối chiếu, hãy lập quyết định cho phiếu gộp:

1. Đối tượng nào được đổi liên kết danh tính nhưng phải giữ nguyên mã nghiệp vụ? Có được nhập `LK-401` và `LK-402` thành một lượt không?
2. Những việc nào cần giải quyết hoặc có người chịu trách nhiệm rõ ràng trước khi cho phép gộp?
3. Sau gộp, số người bệnh còn phải trả, bảo hiểm còn phải trả và tiền chờ hoàn lần lượt là bao nhiêu? Giải thích vì sao không chỉ hiển thị một số dư thuần.
4. Cần bằng chứng nào để kết luận `KQ-401-02` đã được xử lý đúng trên cổng người bệnh?
5. Nếu yêu cầu gộp được gửi lại do mất kết nối, điều gì phải giữ nguyên về kết quả, khoản thu và cấp phát?

### 8.3. Tự đối chiếu

<details>
<summary>Xem lời giải cho năm quyết định của sản phẩm mẫu</summary>

**1. Quan hệ nghiệp vụ:** giữ nguyên hai mã lượt `LK-401`, `LK-402` và các mã chỉ định, kết quả, chứng từ, yêu cầu bảo hiểm. Đổi hoặc ánh xạ liên kết danh tính theo thiết kế; không tạo lần cấp phát mới cho `DV-402-01`. Giữ được đường dẫn từ mã nguồn `HS-0829` đến hồ sơ đích và từ mỗi chứng từ đến lượt gốc. Hai lượt là hai lần phục vụ thật nên không nhập thành một lượt.

**2. Các việc cần xử lý:** hai lịch hẹn cần quyết định lịch giữ lại; cổng người bệnh đang hiển thị sai phiên bản hiện hành cần được sửa và xác nhận. Khoản thu bổ sung và khoản hoàn phải có người phụ trách, chứng từ tham chiếu và trạng thái chính xác. Theo quy tắc thực hành ở bài này, chưa cho gộp hoàn tất khi xung đột kết quả còn tồn tại hoặc lịch trùng chưa có quyết định. Khoản công nợ còn mở không tự nó cấm gộp, nếu hệ thống giữ đúng từng nghĩa vụ và bộ phận tài chính xác nhận có thể tiếp tục xử lý sau gộp.

**3. Đối chiếu số tiền:**

```text
Giá trị dịch vụ còn hiệu lực = 770.000 - 150.000 = 620.000
Phân bổ trách nhiệm         = 370.000 + 200.000 + 50.000 = 620.000
Tiền người bệnh đã nộp      = 320.000 đã phân bổ + 150.000 chờ hoàn = 470.000
Người bệnh còn phải trả     = 370.000 - 320.000 = 50.000
Bảo hiểm còn phải trả       = 200.000 - 0 = 200.000
Tiền còn phải hoàn          = 150.000 - 0 = 150.000
```

Nếu lấy 370.000 trừ thẳng 470.000 sẽ ra âm 100.000. Con số đó không thể hiện nghĩa vụ thu 50.000 và nghĩa vụ hoàn 150.000 đang cùng tồn tại. Chỉ khi có quy trình cho phép và quyết định bù trừ được phê duyệt mới có thể chuyển 50.000 từ khoản chờ hoàn sang khoản phải thu và còn hoàn 100.000. Đó là giao dịch tài chính riêng, không phải tác dụng mặc định của gộp hồ sơ. Trong tình huống gốc chưa có quyết định này.

**4. Kết quả:** cần xác nhận mã kết quả và quan hệ `v2` thay thế `v1` vẫn đúng; cổng người bệnh hiển thị `v2` là bản hiện hành; `v1` không còn bị trình bày nhầm là bản mới nhất; tài liệu và lịch sử chỉ được xem bằng quyền phù hợp. Chỉ nhìn một thông báo “đồng bộ thành công” chưa đủ nếu chưa đối chiếu đúng đối tượng và phiên bản.

**5. Gửi lại yêu cầu:** cùng mã yêu cầu gộp phải trả lại trạng thái đã có hoặc tiếp tục từ bước chưa hoàn tất, không sao chép lại kết quả, không thu/hoàn thêm tiền, không gửi chỉ định mới và không cấp phát thêm. Nếu nội dung yêu cầu thay đổi, phải phát hiện khác biệt thay vì coi là lần gửi lặp hợp lệ.

</details>

### 8.4. Phiếu quyết định và nghiệm thu hoàn chỉnh

Đây là phần tiếp diễn **giả lập** của đúng tình huống trên, không bổ sung giao dịch thu/hoàn hay thay đổi trách nhiệm viện phí. Phiếu `GP-027` có nguồn `HS-0829`, đích `HS-0104`, bằng chứng cùng người `XM-027`; vai trò đề nghị `TN-01` và phê duyệt `DG-01` là hai người khác nhau trong mô hình phân quyền của cơ sở học tập.

| Mốc xử lý ngày 18/06/2027 | Quyết định/bằng chứng ghi vào phiếu | Đầu ra kiểm chứng được |
|---|---|---|
| 09:00, kiểm kê | Danh sách theo mục 8.1; phiếu đang chờ đối chiếu | Chưa cho thực hiện gộp vì lịch trùng và cổng còn bản kết quả cũ |
| 09:05, tiếp nhận xử lý lịch riêng | `TN-01` ghi quyết định giữ `LH-701`, hủy `LH-702` với lý do đặt trùng sau xác minh; cập nhật trạng thái thông báo theo kênh đã được cho phép | `LH-701` còn chỗ; `LH-702` vẫn có lịch sử, trả lại chỗ trùng; không có khoản đặt trước cần hoàn |
| 09:06, đơn vị sở hữu kết quả và vận hành cổng đối chiếu | Bằng chứng `DC-KQ-027` ghi `KQ-401-02`, chỉ định `CD-401-02`, bản hiện hành `v2`, quan hệ thay thế `v1`; kiểm tra bằng tài khoản được phép | Cổng hiển thị `v2`; `v1` chỉ còn trong lịch sử theo quyền; không chỉnh sửa tệp đã ký |
| 09:07, tài chính xác nhận | `TC-01` nhận xử lý riêng khoản người bệnh còn phải trả 50.000, bảo hiểm còn phải trả 200.000 và tiền chờ hoàn 150.000; các chứng từ giữ liên kết gốc | Phiếu ghi rõ chưa thu bổ sung, chưa nhận tiền bảo hiểm, chưa hoàn và chưa bù trừ; giảm trừ cơ sở 50.000 không thành khoản phải thu |
| 09:08, kiểm tra lại và duyệt | Tập mã, phiên bản và trạng thái trọng yếu không đổi ngoài các xử lý đã ghi; quyền cổng và người đại diện được rà soát; `DG-01` duyệt đúng tập dữ liệu này | Cho phép gộp danh tính với công việc tài chính còn mở đã có chủ trách nhiệm; nếu tập dữ liệu đổi phải kiểm tra lại |
| 09:10, thực hiện và nghiệm thu | Dùng mã yêu cầu duy nhất `GP-027`; trung tâm, hệ thống sở hữu và cổng xác nhận ánh xạ đúng; thử gửi lại cùng nội dung | Mã nguồn dẫn về đích; vẫn hai lượt `LK-401`, `LK-402`; `XP-402-01` không phát sinh bản mới; các số tiền không đổi; trạng thái gộp “Đã đối chiếu hoàn tất”, tài chính vẫn mở |

**Sản phẩm bàn giao:** phiếu `GP-027` kèm tập mã trước–sau, quyết định hủy lịch, bằng chứng phiên bản, xác nhận tài chính, kiểm tra quyền và nhật ký phê duyệt/thực hiện. “Gộp hoàn tất” chỉ kết thúc công việc liên kết danh tính, không tuyên bố đã hoàn tiền hoặc đã tất toán bảo hiểm. Hệ thống không dùng phiếu gộp để sinh chỉ định, chứng từ cấp phát hay dòng tiền mới.

**Ba lựa chọn thiết kế và lý do:**

1. **Giữ mã lượt/chỉ định/chứng từ, thay liên kết danh tính có ánh xạ:** các hệ thống ngoài đang tham chiếu những mã này; đổi mã làm đứt khả năng tra cứu và có thể bị hiểu là lệnh mới.
2. **Tách trạng thái gộp khỏi trạng thái kết quả, lịch và tài chính:** từng đơn vị xác nhận đúng phần việc sở hữu; không để một nhãn “thành công” che lịch trùng, bản kết quả cũ hoặc khoản hoàn chưa xử lý.
3. **Đối chiếu nghĩa vụ và dòng tiền theo từng dòng, không dùng số thuần:** bảo toàn đồng thời khoản phải thu 50.000 và phải hoàn 150.000; giữ bảo hiểm là bên chịu riêng, tránh lấy giảm trừ cơ sở bù vào bảo hiểm.

**Nhánh ngoại lệ:** nếu lúc 09:08 xuất hiện chỉ định mới `CD-401-03` hoặc cổng vẫn chưa xác nhận `v2`, phiếu không được đi tới mốc 09:10. Trả về bước đối chiếu tương ứng, cập nhật tập kiểm kê và duyệt lại phần bị ảnh hưởng; không xóa chỉ định mới, phát hành lại kết quả hay tự gửi lệnh tạo dịch vụ để ép đồng bộ. Nếu chỉ trung tâm đã liên kết mà cổng mất kết nối, ghi “Đang đồng bộ”, nêu người xử lý và chưa xác nhận hoàn tất; gửi lại tiếp tục bằng `GP-027`, không tạo phiếu gộp khác để né lỗi.

## 9. Quyết định cho phép, có điều kiện hoặc dừng

Cần phân biệt “có việc đang mở nhưng kiểm soát được” với “không biết dữ liệu đang ở trạng thái nào”. Không nên bắt mọi công nợ phải bằng không; cũng không nên gộp khi thiếu đối chiếu chỉ vì đã xác minh cùng người.

| Tình trạng | Quyết định phù hợp trong mô hình bài học | Bằng chứng cần có |
|---|---|---|
| Danh tính chưa chắc chắn hoặc có dữ liệu của người khác | Dừng | Kết luận xác minh của bộ phận có thẩm quyền trước khi tiếp tục |
| Hai lượt thật, dữ liệu đầy đủ, không có xung đột | Có thể gộp danh tính | Danh sách mã và quan hệ được bảo toàn |
| Chỉ định đang thực hiện, chưa biết cách ánh xạ với hệ thống ngoài | Chưa cho thực hiện | Kế hoạch đồng bộ và xác nhận không tạo yêu cầu lặp |
| Kết quả có phiên bản hiện hành không nhất quán | Dừng hoàn tất | Bằng chứng phiên bản đúng đã được xử lý tại các nơi cần thiết |
| Dịch vụ đã hủy, khoản phí đã điều chỉnh, khoản hoàn còn mở và được theo dõi rõ | Có thể cho phép có điều kiện | Tài chính xác nhận giữ được khoản chờ hoàn, bên nhận và chứng từ gốc |
| Yêu cầu bảo hiểm trùng cho cùng một dòng dịch vụ | Chưa cho hoàn tất | Đối chiếu từng yêu cầu và xử lý trùng bởi bộ phận phụ trách |
| Tích hợp tạm mất kết nối, không xác định có thông điệp đang chờ hay không | Hoãn hoặc xử lý theo phương án ngoại lệ được duyệt | Phạm vi ảnh hưởng, người phê duyệt và cơ chế ngăn truy cập/ghi sai trong thời gian chờ |

“Có điều kiện” phải nêu điều kiện cụ thể, người chịu trách nhiệm và điểm kiểm tra đóng việc; không dùng như một cách bỏ qua lỗi. Nếu sản phẩm không hỗ trợ trạng thái chuyển tiếp an toàn, lựa chọn đúng có thể là chưa gộp.

## 10. Quyền truy cập và phân tách trách nhiệm

Gộp hồ sơ có thể vô tình mở rộng quyền xem: nhân viên trước đây chỉ thấy một phần dữ liệu nay có thể thấy toàn bộ lịch sử của hai hồ sơ. Trước khi cho gộp, kiểm tra quyền theo vai trò, cơ sở, đơn vị và phạm vi công việc, không chỉ quyền “xem người bệnh”.

| Vai trò | Phần việc cần làm | Giới hạn cần nêu rõ |
|---|---|---|
| Tiếp nhận/quản lý định danh | Xác minh hành chính, đề nghị gộp, xử lý lịch hẹn theo quyền | Không tự sửa kết quả đã xác nhận hoặc phê duyệt hoàn tiền |
| Người phê duyệt gộp | Xem bằng chứng cần thiết, quyết định hồ sơ đích và ngoại lệ | Không mặc định có quyền đọc toàn bộ tài liệu chuyên môn hoặc tự ký thay |
| Đơn vị thực hiện dịch vụ | Xác nhận mã chỉ định, trạng thái thực hiện, phiên bản kết quả | Không tự chuyển nghĩa vụ viện phí giữa người bệnh và bảo hiểm |
| Bộ phận cấp phát | Xác nhận chứng từ xuất, bàn giao và điều chỉnh liên quan | Không phát lại chỉ vì hồ sơ được gộp |
| Tài chính/bảo hiểm | Đối chiếu khoản phí, thu, hoàn, bên chịu phí và yêu cầu thanh toán | Chỉ xem thông tin chuyên môn cần thiết cho nhiệm vụ được giao |
| Vận hành tích hợp/quản trị | Theo dõi thông điệp, ánh xạ, lỗi và phục hồi theo quyền | Không được dùng tài khoản kỹ thuật để bỏ qua phê duyệt nghiệp vụ |

Đây là khung phân quyền minh họa, không phải danh sách chức danh bắt buộc cho mọi cơ sở. Với thao tác rủi ro cao, thiết kế có thể yêu cầu người đề nghị và người duyệt khác nhau. Quyền xem, đề nghị gộp, duyệt, thực hiện, hoàn tiền, điều chỉnh kết quả và sửa ánh xạ phải được tách hoặc cấp rõ ràng.

Cũng cần kiểm tra tài khoản cổng người bệnh và người đại diện được ủy quyền. Hai hồ sơ cùng người không có nghĩa mọi tài khoản từng được liên kết đều được xem toàn bộ hồ sơ đích. Nếu còn tranh chấp chủ tài khoản hoặc ủy quyền, giữ lại quyền tối thiểu và giải quyết trước khi mở quyền. Nhật ký không nên chép toàn bộ nội dung kết quả hay giấy tờ định danh khi chỉ cần mã tham chiếu.

## 11. Kiểm soát thời điểm gộp và dữ liệu phát sinh đồng thời

Ảnh chụp kiểm kê lúc 09:00 có thể không còn đúng lúc 09:10. Trong khoảng đó, nhân viên có thể tạo chỉ định, kết quả được ký, giao dịch thanh toán được xác nhận hoặc đối tác bảo hiểm gửi phản hồi.

Một trình tự nghiệp vụ an toàn cần mô tả rõ:

1. **Chốt danh sách và phát hiện thay đổi:** ghi nhận các mã cùng phiên bản/trạng thái đang dùng để xét duyệt.
2. **Kiểm tra lại trước khi cam kết gộp:** nếu xuất hiện đối tượng mới hoặc trạng thái trọng yếu thay đổi, trả phiếu về bước đối chiếu liên quan. Không dùng chữ ký duyệt cũ cho một tập dữ liệu khác.
3. **Kiểm soát ghi mới:** tùy khả năng sản phẩm, tạm hạn chế thao tác có rủi ro hoặc chuyển hướng rõ sang mã đang hoạt động. Màn hình đang mở cần nhận biết hồ sơ đã thay đổi.
4. **Thực hiện ánh xạ có mã yêu cầu duy nhất:** bảo toàn khóa nghiệp vụ và đánh dấu tiến trình từng hệ thống.
5. **Đối chiếu sau chuyển:** chỉ công bố hoàn tất khi các điều kiện quan trọng đã đạt; nếu tích hợp còn chờ, hiển thị trạng thái thực và hạn chế hành động có thể gây nhầm.

Không giả định một giao dịch trong cơ sở dữ liệu trung tâm sẽ tự bảo đảm toàn bộ hệ thống xét nghiệm, cổng người bệnh, kho và viện phí cập nhật đồng thời. Cần định nghĩa các mốc như “đã liên kết tại hệ thống trung tâm”, “đang đồng bộ” và “đã đối chiếu hoàn tất”.

Nếu một bước thất bại, người vận hành cần biết đã làm tới đâu, đối tượng nào có thể tiếp tục sử dụng và cách gửi lại không tạo bản ghi lặp. Không tự tạo mã hồ sơ thứ ba để né lỗi. Không tự “tách lại” sau khi đã phát sinh thêm kết quả, thu tiền hoặc cấp phát; việc phục hồi cần đánh giá ảnh hưởng và phê duyệt, bảo toàn chứng từ và lịch sử thay vì xóa dấu vết.

## 12. Bằng chứng hoàn tất và các ca kiểm chứng

### 12.1. Hồ sơ kiểm soát sau gộp

Tối thiểu cần tìm lại được:

- Mã yêu cầu gộp, nguồn–đích, thời điểm, người đề nghị, người duyệt và người thực hiện hoặc dịch vụ thực hiện.
- Lý do, tham chiếu xác minh danh tính và danh sách ngoại lệ đã xử lý.
- Tập mã lượt, chỉ định, kết quả, phiên bản và chứng từ trước–sau; đối tượng nào giữ nguyên, đối tượng nào chỉ thay liên kết.
- Ánh xạ mã nguồn phục vụ tra cứu cũ và các hệ thống tích hợp; trạng thái gửi, nhận và đối chiếu.
- Số viện phí theo từng bên chịu, tiền đã phân bổ, tiền chờ hoàn và các giao dịch điều chỉnh riêng nếu có.
- Các thay đổi quyền truy cập, trạng thái tài khoản liên quan và người chịu trách nhiệm xác nhận.

Lịch sử nên cho phép trả lời: “Kết quả này ban đầu thuộc mã nào?”, “Ai cho phép liên kết?”, “Vì sao số tiền thay đổi?” và “Biến động đó do gộp hay do một giao dịch điều chỉnh riêng?”. Chỉ ghi một dòng “đã gộp thành công” không trả lời được các câu hỏi này.

### 12.2. Bộ ca kiểm chứng tối thiểu cho tình huống

| Ca kiểm chứng | Hành động/dữ kiện | Kết quả mong đợi |
|---|---|---|
| Hai lượt hợp lệ | Gộp `HS-0829` vào `HS-0104` sau khi xử lý điều kiện | Vẫn có `LK-401` và `LK-402`, không tạo lượt mới, tra được nguồn gốc |
| Đặt trùng lịch | `LH-701` và `LH-702` cùng tài nguyên, khung giờ | Cảnh báo và yêu cầu quyết định riêng; lịch bị hủy có lý do, lịch giữ lại còn đúng chỗ |
| Kết quả điều chỉnh | Nguồn có `v2`, cổng còn `v1` | Không cho xác nhận hoàn tất khi chưa sửa bất nhất; sau xử lý giữ cả lịch sử và bản hiện hành |
| Hủy sau thu tiền | `DV-401-03` đã hủy, tiền chưa hoàn | Phí hiệu lực bằng 0; khoản chờ hoàn 150.000 vẫn truy được; không xóa phiếu thu |
| Chia bên chịu phí | Dữ liệu trong bảng viện phí | Người bệnh nợ 50.000; bảo hiểm nợ 200.000; chờ hoàn 150.000; giảm trừ 50.000 không thành công nợ |
| Đã cấp phát | `XP-402-01` đã xác nhận bàn giao | Không thêm chứng từ xuất hoặc lần cấp phát khi gộp/gửi lại |
| Gửi lại cùng yêu cầu | Lần đầu đã xử lý nhưng phản hồi bị mất | Không nhân đôi ánh xạ, kết quả, khoản thu, khoản hoàn hoặc yêu cầu bảo hiểm |
| Có dữ liệu mới sau duyệt | Phát sinh chỉ định sau thời điểm kiểm kê | Phát hiện ảnh chụp đã cũ; kiểm tra lại phần bị ảnh hưởng trước khi tiếp tục |
| Thiếu quyền | Nhân viên tiếp nhận thử xem lịch sử kết quả ngoài phạm vi | Không mở rộng quyền chỉ vì đã gộp; thao tác bị từ chối và có lưu vết phù hợp |
| Lỗi tích hợp | Trung tâm đã cập nhật, một hệ thống ngoài chưa xác nhận | Trạng thái chưa hoàn tất rõ ràng; có người xử lý; không âm thầm gửi lệnh tạo mới |

Các số đếm trước–sau phải được giải thích nếu khác. Ví dụ, một lịch hẹn bị hủy theo quyết định riêng vẫn cần tồn tại trong lịch sử; đó không phải lý do chấp nhận mất một bản ghi khỏi đối chiếu.

## 13. Điểm cần chốt với cơ sở trước khi đặc tả

Người phân tích nghiệp vụ cần chốt bằng ngôn ngữ vận hành, không để các quyết định sau ẩn trong mã xử lý:

- Tiêu chí chọn hồ sơ đích và cách tra cứu mã cũ; ai đủ thẩm quyền xác minh và phê duyệt.
- Loại lượt/chỉ định đang mở nào có thể gộp, điều kiện đồng bộ và ai quyết định thời điểm phù hợp.
- Cách phân biệt bản gửi lặp với hai giao dịch hợp lệ; quy trình xử lý riêng khi lượt hoặc khoản phí thực sự bị tạo trùng.
- Nguồn sở hữu kết quả, cách giữ bản điều chỉnh, cơ chế phát hành lại và quyền xem lịch sử.
- Trạng thái công nợ nào cho phép gộp; cách theo dõi tiền chờ hoàn, khoản bảo hiểm dự kiến/đã chấp nhận/đã thanh toán; quy tắc bù trừ nếu có.
- Phạm vi quyền được giữ, bị thu hồi hoặc phải xác nhận lại sau gộp, đặc biệt trên cổng người bệnh và tài khoản người đại diện.
- Điều kiện công bố hoàn tất, xử lý gửi lại, lỗi giữa chừng và quy trình sửa gộp sai có kiểm soát.

**Kết luận:** trước khi gộp, phải kiểm tra không chỉ “đúng người” mà còn “đúng lượt, đúng chỉ định, đúng phiên bản kết quả, đúng nghĩa vụ tài chính và đúng người được xem”. Một lần gộp đạt yêu cầu thống nhất được danh tính mà không xóa lịch sử, không nhập nhầm các lần phục vụ, không phát sinh dịch vụ hay dòng tiền mới và không làm rộng quyền truy cập ngoài phạm vi được phép.

## 14. Lỗi thường gặp và cách sửa

| Biểu hiện/cách làm sai | Nguyên nhân và hệ quả vận hành | Cách sửa cụ thể |
|---|---|---|
| Xóa một lượt chỉ vì hai hồ sơ đã xác minh cùng người và cùng ngày khám | Nhầm danh tính với lần phục vụ; mất chỉ định, chứng từ hoặc lịch sử của lượt thật | Giữ cả hai mã lượt; đối chiếu nguồn tạo và bằng chứng tiếp nhận. Chỉ xử lý lượt tạo lặp bằng quyết định nghiệp vụ riêng, không suy ra từ gộp hồ sơ |
| Xóa một lịch trùng và cho rằng số đếm giảm là bình thường | Nhầm hủy với xóa; không còn lý do hủy, trả chỗ hoặc bằng chứng thông báo | Giữ lịch bị hủy trong tập đối chiếu, ghi người quyết định và lý do; kiểm tra lịch giữ lại, tài nguyên và đặt trước. Sai: mất `LH-702` → Đúng: `LH-702` có trạng thái hủy, lịch sử còn truy được |
| Chép `v2` sang đích rồi bỏ `v1`, hoặc chỉ kiểm tra “đã đồng bộ” | Bỏ qua lịch sử và nơi phát hành; có thể mất bằng chứng điều chỉnh hoặc cổng vẫn hiển thị bản cũ | Kiểm tra mã kết quả, chỉ định, phiên bản hiện hành và quan hệ thay thế ở nguồn lẫn cổng; lưu bằng chứng theo quyền, không sửa tệp đã ký |
| Lấy tổng người bệnh chịu trừ toàn bộ tiền đã nộp, tự bù trừ phần âm | Không tách phân bổ thanh toán với tiền chờ hoàn; che khoản nợ và vượt thẩm quyền hoàn/bù trừ | Đối chiếu từng dòng: nghĩa vụ trừ thu đã phân bổ; theo dõi hoàn riêng. Với mẫu: phải thu 50.000 và chờ hoàn 150.000, không ghi chỉ “dư 100.000” |
| Đánh dấu bảo hiểm đã thanh toán khi yêu cầu mới được chấp nhận; chuyển giảm trừ cơ sở thành nợ bảo hiểm | Gộp trạng thái xét duyệt với dòng tiền, nhầm ưu đãi với bên trả; sai công nợ và báo cáo | Tách dự kiến/chấp nhận/đã nhận tiền; giữ mã yêu cầu và phân bổ từng dòng. `BH-401` vẫn nợ 200.000, giảm trừ 50.000 không tạo một bên nợ mới |
| Gửi lại thông điệp tạo chỉ định hoặc cấp phát khi đổi mã hồ sơ | Coi cập nhật danh tính là giao dịch mới; lặp dịch vụ, xuất kho hoặc yêu cầu thanh toán | Dùng mã yêu cầu duy nhất và ánh xạ nghiệp vụ; kiểm tra trạng thái bước đã làm trước khi gửi lại. Giữ `XP-402-01`, không sinh chứng từ xuất mới |
| Tài khoản từng liên kết với hồ sơ nguồn được xem toàn bộ hồ sơ đích ngay sau gộp | Dùng liên kết danh tính thay cho ủy quyền; mở rộng truy cập ngoài phạm vi được phép | Rà soát vai trò, phạm vi, tài khoản và đại diện; cấp quyền tối thiểu. Tách quyền đề nghị, duyệt, hoàn tiền và sửa kết quả; lưu vết cả thao tác bị từ chối |
| Thực hiện theo ảnh chụp cũ dù có chỉ định hoặc phản hồi bảo hiểm mới | Coi phê duyệt một tập dữ liệu là phê duyệt mọi thay đổi; bỏ sót đối tượng phát sinh | Kiểm tra lại phiên bản/trạng thái trước cam kết; đưa phần thay đổi về đối chiếu và phê duyệt tương ứng. Không đóng phiếu khi tích hợp chưa xác nhận điều kiện trọng yếu |

## 15. Bài thực hành

Mỗi bài dưới đây là **một tình huống giả lập độc lập**, không cộng tiền hoặc tái sử dụng quyết định của bài khác. Chỉ phân tích quy trình, không suy luận chuyên môn y khoa.

### Bài 1. Phân loại đối tượng và bất biến khi gộp

**Đầu vào:** `HS-211` và `HS-511` đã được xác minh cùng người; cơ sở chọn `HS-211` làm đích. `LH-811` là lịch chưa tiếp nhận, không đặt trước. `LK-811` và `LK-812` là hai lần tiếp nhận thật khác ngày; mỗi lượt có một chỉ định riêng `CD-811`, `CD-812` cùng tên dịch vụ. Mỗi chỉ định có kết quả riêng `KQ-811`, `KQ-812`; không có dấu hiệu gửi lặp, chưa có xung đột phiên bản hoặc công nợ.

**Đầu ra:** lập bảng sáu loại đối tượng (hồ sơ, lịch hẹn, lượt, chỉ định, kết quả, ánh xạ mã cũ), chỉ rõ liên kết nào thay đổi và mã/quan hệ nào phải giữ. Kết luận có được xóa một chỉ định vì trùng tên hoặc nhập hai lượt hay không, kèm lý do.

### Bài 2. Hai chướng ngại độc lập: lịch trùng và kết quả cũ trên cổng

**Đầu vào:** hai hồ sơ cùng người đã xác minh có lịch `LH-921`, `LH-922`, cùng cơ sở, tài nguyên và khung 10:40 ngày 14/09/2027; cả hai chưa tiếp nhận, không đặt trước. Chưa có quyết định lịch giữ lại. Kết quả `KQ-921` thuộc chỉ định `CD-921` đã có `v3` được người có thẩm quyền xác nhận thay thế `v2`, nhưng cổng còn trình bày `v2` như bản hiện hành. Không có tranh chấp danh tính, công nợ hoặc dữ liệu mới khác. Quy tắc cơ sở yêu cầu giải quyết hai chướng ngại này trước khi hoàn tất gộp.

**Đầu ra:** lập hai dòng xử lý gồm chướng ngại, vai trò phụ trách, quyết định/bằng chứng cần có và điều kiện đóng việc. Viết hai tiêu chí Given–When–Then chứng minh giải quyết lịch không tự đồng nghĩa đã giải quyết kết quả. Không tự chọn lịch giữ lại khi chưa có quyết định.

### Bài 3. Đối chiếu hủy dịch vụ đã thu tiền

**Đầu vào:** cặp hồ sơ đã xác minh cùng người có một lượt hợp lệ. Tổng phí ban đầu 390.000 VND; một dịch vụ 90.000 đã hủy và điều chỉnh phí về 0, chưa hoàn. Phí còn hiệu lực 300.000 được phân bổ: người bệnh 180.000, bảo hiểm chấp nhận 100.000 nhưng chưa trả, giảm trừ cơ sở đã duyệt 20.000. Người bệnh đã nộp 230.000, trong đó 140.000 phân bổ cho dịch vụ còn hiệu lực, 90.000 giữ chờ hoàn. Không có thuế, phí, làm tròn, giao dịch hay quyết định bù trừ khác.

**Đầu ra:** tính phí hiệu lực, kiểm tra cân bằng phân bổ, người bệnh còn phải trả, bảo hiểm còn phải trả và tiền chờ hoàn. Chỉ rõ ba số công nợ/hoàn phải giữ sau gộp; giải thích lỗi nếu màn hình chỉ hiển thị `180.000 − 230.000`. Nêu chứng từ/liên kết không được xóa khi hủy.

### Bài 4. Thiết kế kiểm soát dữ liệu mới, gửi lại và quyền truy cập

**Đầu vào:** phiếu `GP-204` gộp `HS-504` vào `HS-104`, danh tính đã xác minh. Lúc 09:00 chụp kiểm kê và duyệt; 09:01 có thêm `CD-204-NEW` hợp lệ trên hồ sơ nguồn. Hệ thống chưa cam kết gộp tại thời điểm phát sinh này. Sau khi kiểm kê và duyệt lại phần thay đổi lúc 09:03, trung tâm cập nhật ánh xạ lúc 09:05 nhưng cổng mất kết nối, chưa xác nhận ánh xạ và phiên bản kết quả; phiếu ở trạng thái “Đang đồng bộ”. Lúc 09:06 nhận lại `GP-204` cùng nội dung đã duyệt lại. `TN-204` chỉ có quyền đề nghị, không duyệt gộp hoặc đọc lịch sử kết quả; `DG-204` có quyền duyệt nhưng không được ký thay kết quả. Không có thay đổi tài chính.

**Đầu ra:** viết tối thiểu bốn tiêu chí Given–When–Then phủ việc ảnh chụp cũ, gửi lại sau cập nhật một phần, chưa được hoàn tất khi cổng chưa xác nhận và kiểm tra thiếu quyền. Mỗi tiêu chí nêu trạng thái mong đợi, đối tượng phải giữ và bằng chứng lưu vết; kết thúc bằng danh sách điều kiện cho phép đóng phiếu.

<details>
<summary>Đáp án gợi ý cho 4 bài thực hành</summary>

**Bài 1.** Một bảng đạt yêu cầu có thể là:

| Loại | Liên kết sau gộp | Bất biến |
|---|---|---|
| Hồ sơ | Danh tính hoạt động là `HS-211`; nguồn được đánh dấu/tham chiếu theo thiết kế | Bằng chứng cùng người và lịch sử nguồn không mất |
| Lịch hẹn | `LH-811` dẫn tới danh tính đích | Mã hẹn, thời điểm, tài nguyên và trạng thái chưa tiếp nhận giữ nguyên |
| Lượt khám | Cả `LK-811`, `LK-812` dẫn về cùng người | Vẫn là hai lượt thật, giữ ngày và đơn vị phục vụ |
| Chỉ định | `CD-811` vẫn thuộc `LK-811`, `CD-812` vẫn thuộc `LK-812` | Giữ hai mã, trạng thái và giao dịch nguồn; không gửi yêu cầu mới |
| Kết quả | `KQ-811` thuộc `CD-811`, `KQ-812` thuộc `CD-812` | Giữ mã, phiên bản, nội dung và thẩm quyền phát hành |
| Ánh xạ mã cũ | Tra `HS-511` tìm được `HS-211` | Có lý do, mã phiếu, người duyệt, thời điểm và đường dẫn truy nguyên |

Không nhập lượt hoặc xóa chỉ định: cùng người và cùng tên dịch vụ không làm hai giao dịch hợp lệ trở thành một. Đây là thay đổi danh tính liên kết, không phải quyết định hủy giao dịch.

**Bài 2.** Tiếp nhận có quyền phải lấy quyết định lịch giữ lại, hủy lịch còn lại có lý do, trả chỗ và kiểm tra thông báo; cả hai mã vẫn tra được. Đơn vị sở hữu kết quả xác nhận `v3`, vận hành cổng xác nhận đúng `KQ-921`/`CD-921`, quan hệ thay thế `v2` và quyền xem lịch sử. Hai vai trò này xử lý hai đối tượng khác nhau nên không thể đóng thay cho nhau.

- **Given** lịch đã có quyết định giữ/hủy hợp lệ nhưng cổng còn `v2` như bản hiện hành; **When** đề nghị hoàn tất; **Then** phiếu vẫn chờ đối chiếu kết quả, lưu bằng chứng lịch đã xử lý và chướng ngại còn lại, không xóa `v2`.
- **Given** cổng đã xác nhận `v3` và lịch chưa có quyết định; **When** đề nghị hoàn tất; **Then** vẫn chờ xử lý lịch, giữ `LH-921`/`LH-922`, không tự chọn một lịch. Chỉ hoàn tất sau khi cả hai điều kiện cùng đạt và kiểm tra lại dữ liệu trước cam kết.

**Bài 3.** Phí hiệu lực `390.000 − 90.000 = 300.000`; phân bổ `180.000 + 100.000 + 20.000 = 300.000`. Tiền nộp `230.000 = 140.000 phân bổ + 90.000 chờ hoàn`. Người bệnh còn trả `180.000 − 140.000 = 40.000`; bảo hiểm còn trả `100.000 − 0 = 100.000`; tiền chờ hoàn `90.000 − 0 = 90.000`. Ba số này không đổi chỉ vì gộp danh tính. Số thuần âm 50.000 che đồng thời nợ 40.000 và phải hoàn 90.000; chưa được tự bù trừ. Giữ phí gốc, chứng từ điều chỉnh hủy, phiếu thu, phân bổ và bên nhận hoàn gốc; khoản giảm trừ 20.000 không phải nợ của bảo hiểm hoặc một khoản thu của cơ sở.

**Bài 4.** Bộ tiêu chí tối thiểu:

1. **Given** phiếu dùng ảnh chụp 09:00; **When** phát hiện `CD-204-NEW` trước cam kết; **Then** phiếu chuyển về chờ đối chiếu phần thay đổi, giữ nguyên chỉ định mới và quan hệ với lượt gốc, ghi phiên bản kiểm kê mới và phê duyệt 09:03. Không dùng phê duyệt cũ cho dữ liệu mới.
2. **Given** trung tâm đã cập nhật, cổng chưa xác nhận; **When** nhận lại `GP-204` với cùng nội dung đã duyệt; **Then** tiếp tục hoặc trả trạng thái bước đang chờ, không tạo mã yêu cầu khác, không tạo chỉ định, kết quả, khoản thu/hoàn hoặc cấp phát mới. Nhật ký thể hiện lần gửi lại và bước đã xử lý, vì gửi lặp không phải giao dịch mới.
3. **Given** chưa có xác nhận ánh xạ/phiên bản từ cổng; **When** yêu cầu đóng phiếu; **Then** giữ “Đang đồng bộ”, giữ mã và lịch sử kết quả, ghi lỗi và người phụ trách. Chỉ một xác nhận nhận thông điệp không đủ chứng minh đối tượng và phiên bản đã đúng.
4. **Given** `TN-204` chỉ được đề nghị; **When** thử duyệt hoặc đọc lịch sử kết quả; **Then** từ chối thao tác, không đổi trạng thái phê duyệt hoặc mở dữ liệu, lưu vai trò và loại hành động bị từ chối, không chép nội dung kết quả vào nhật ký. `DG-204` duyệt gộp được nhưng không được dùng quyền đó để ký lại kết quả.

Đóng phiếu khi tập mã/phiên bản hiện tại đã được duyệt, trung tâm và cổng đối chiếu đúng, chỉ định mới vẫn có đủ quan hệ, thử gửi lại không nhân bản, quyền không mở rộng và nhật ký đầy đủ. Trạng thái tài chính được xác nhận không đổi. Các điều kiện này chứng minh hoàn tất nghiệp vụ, thay vì chỉ chứng minh lệnh trung tâm đã chạy.

</details>

## 16. Câu hỏi tự kiểm tra

1. Vì sao không thể dùng số lượng kết quả bằng nhau trước–sau để kết luận dữ liệu được giữ toàn vẹn?
2. Hồ sơ đã xác minh cùng người có cho phép mọi tài khoản cổng từng liên kết được xem toàn bộ hồ sơ đích không? Vì sao?
3. Điểm khác nhau giữa “dịch vụ đã hủy” và “khoản tiền đã hoàn” là gì?
4. Vì sao bảo hiểm chấp nhận chi trả chưa có nghĩa người bệnh hoặc cơ sở đã nhận tiền?
5. Nếu nhận cùng mã yêu cầu gộp nhưng nội dung nguồn–đích khác lần trước, có nên coi đó là một lần gửi lại hợp lệ không?
6. Khi nào một khoản công nợ còn mở không nhất thiết buộc dừng gộp, và điều gì vẫn phải được kiểm soát?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. **Số đếm chỉ là dấu hiệu ban đầu.** Có thể mất một kết quả và thêm nhầm một kết quả khác mà tổng vẫn bằng nhau; cần đối chiếu tập mã, chỉ định/lượt cha, phiên bản, trạng thái và quyền mở tài liệu.
2. **Không.** Liên kết cùng chủ thể không chứng minh quyền của tài khoản hoặc người đại diện; phải xác nhận ủy quyền và phạm vi truy cập để tránh mở toàn bộ lịch sử cho người không được phép.
3. **Hủy là trạng thái dịch vụ và điều chỉnh khoản phí; hoàn là dòng tiền riêng.** Dịch vụ có thể đã hủy, phí hiệu lực bằng 0 nhưng tiền vẫn đang chờ hoàn; phải giữ chứng từ gốc, liên kết điều chỉnh và trạng thái hoàn độc lập.
4. **Chấp nhận là kết quả đối chiếu quyền lợi, nhận tiền là sự kiện thanh toán khác.** Nếu chưa có giao dịch thanh toán/đối soát, phần được chấp nhận vẫn phải theo dõi còn phải thu; không được ghi “đã nhận” để đóng phiếu gộp.
5. **Không.** Mã yêu cầu chỉ nhận diện cùng thao tác khi nội dung nhất quán; thay nguồn–đích là thay phạm vi, cần báo khác biệt và đi qua xác minh/phê duyệt phù hợp, tránh vô tình gộp thêm hồ sơ.
6. **Có thể tiếp tục khi từng nghĩa vụ được bảo toàn và bộ phận tài chính chấp thuận xử lý sau gộp.** Vẫn cần bên chịu/nhận tiền, chứng từ, người phụ trách, trạng thái và điểm đóng việc rõ; không tự bù trừ hoặc coi “gộp xong” là “tất toán xong”.

</details>

## 17. Checklist nghiệm thu

- [ ] Có kết luận cùng người của bộ phận có thẩm quyền, tiêu chí chọn hồ sơ đích và tham chiếu bằng chứng; không suy từ trùng tên.
- [ ] Danh sách kiểm kê chứa mã của cả hai hồ sơ, hệ thống sở hữu, trạng thái, phiên bản và quan hệ cha–con, không chỉ số tổng.
- [ ] Hai lượt thật và các chỉ định hợp lệ vẫn giữ mã; giao dịch nghi bị tạo lặp có quyết định xử lý riêng.
- [ ] Lịch trùng có quyết định giữ/hủy, lý do, trả chỗ và xử lý đặt trước/thông báo theo trường hợp; mã lịch hủy không mất khỏi lịch sử.
- [ ] Kết quả giữ liên kết đúng chỉ định/lượt, bản hiện hành và bản bị thay thế; tài liệu đã ký không bị sửa âm thầm.
- [ ] Cổng người bệnh đã đối chiếu đúng mã và phiên bản được phép phát hành; không chỉ dựa vào thông báo gửi thành công.
- [ ] Phí hiệu lực cân bằng với phần người bệnh, bảo hiểm và giảm trừ đã duyệt; không biến giảm trừ thành công nợ của một bên khác.
- [ ] Khoản thu đã phân bổ, bảo hiểm đã/chưa nhận và tiền chờ hoàn được ghi riêng; dịch vụ hủy sau thu có chứng từ điều chỉnh, không xóa phiếu thu.
- [ ] Quyền đề nghị/duyệt/thực hiện, điều chỉnh kết quả và hoàn tiền được kiểm tra; tài khoản cổng và người đại diện không được mở quyền theo gộp một cách mặc định.
- [ ] Có kiểm tra dữ liệu mới trước cam kết và đường quay lại đối chiếu; trạng thái chuyển tiếp chỉ rõ hệ thống chưa xác nhận và người xử lý.
- [ ] Gửi lại cùng nội dung không tạo thêm lượt, chỉ định, kết quả, cấp phát hoặc dòng tiền; cùng mã khác nội dung bị phát hiện.
- [ ] Mã nguồn vẫn tra được đích và lịch sử; nhật ký có lý do, người duyệt/thực hiện, thời điểm, bằng chứng trước–sau và việc tài chính còn mở có chủ trách nhiệm.

## 18. Tài liệu tham khảo

Các tài liệu dưới đây là nguồn HL7 chính thức theo **FHIR R5** để đối chiếu mô hình dữ liệu. Quy trình và số tiền giả lập trong bài là thiết kế học tập, không phải quy định bắt buộc của FHIR, quy tắc chi trả bảo hiểm hoặc hướng dẫn pháp lý cho cơ sở tại Việt Nam.

1. [HL7 FHIR R5 — Patient](https://hl7.org/fhir/R5/patient.html). Tra cứu phần “Linking Patients / Duplicate Patient records” và `Patient.link`, đặc biệt hướng liên kết `replaced-by`/`replaces` để hiểu cách truy nguyên mã nguồn và đích.
2. [HL7 FHIR R5 — Encounter](https://hl7.org/fhir/R5/encounter.html). Tra cứu phạm vi lượt tương tác thực tế so với hoạt động dự kiến trong Appointment, cùng vòng đời trạng thái; cơ sở vẫn phải chốt ranh giới một lượt theo quy trình của mình.
3. [HL7 FHIR R5 — DiagnosticReport](https://hl7.org/fhir/R5/diagnosticreport.html). Tra cứu `basedOn`, `encounter`, `status` và `issued` để đối chiếu liên kết kết quả với yêu cầu/lượt và trạng thái báo cáo, kể cả báo cáo được điều chỉnh; không dùng một trường trạng thái thay cho toàn bộ cơ chế lưu vết phiên bản của sản phẩm.
4. [HL7 FHIR R5 — Account](https://hl7.org/fhir/R5/account.html). Tra cứu phạm vi tài khoản, bên chịu thanh toán và quan hệ với khoản phí; phần phân bổ trách nhiệm/tính số dư còn phụ thuộc hệ thống viện phí, không phải công thức tự động do gộp Patient tạo ra.
