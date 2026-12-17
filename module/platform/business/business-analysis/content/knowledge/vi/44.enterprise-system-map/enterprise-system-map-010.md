# Phân tách quyền yêu cầu, duyệt hoàn, điều chỉnh kho và đối chiếu sổ

## Mục tiêu bài học

Trong bản đồ hệ thống doanh nghiệp, biết dữ liệu đi đâu chưa đủ. BA còn phải xác định ai được yêu cầu thay đổi, ai được chấp thuận, hệ thống nào ghi nhận sự thật và ai kiểm tra kết quả độc lập.

Sau bài này, bạn có thể:

- Tách bốn quyền: đề nghị hoàn tiền, phê duyệt, ghi nhận biến động kho và đối chiếu sổ.
- Đặc tả quyền theo hành động, phạm vi dữ liệu, điều kiện và bằng chứng, thay vì chỉ ghi tên vai trò.
- Kết hợp quy tắc nghiệp vụ với trạng thái liên hệ thống để không hoàn trùng, nhập kho khống hoặc báo hoàn khi tiền còn chờ.
- Viết tình huống nghiệm thu và chỉ số đánh giá việc phân quyền sau thay đổi.

Đây là bài về kiểm soát nghiệp vụ trong mô-đun BUSINESS_ANALYSIS. Không cần thiết kế màn hình quản trị hay viết chương trình để chứng minh một mô hình quyền đúng.

## 1. Vì sao không giao tất cả cho người “xử lý đơn”?

Một lần trả hàng có ít nhất bốn câu hỏi khác nhau:

1. Khách có quyền được hoàn khoản này không?
2. Ai được chấp thuận chi tiền?
3. Hàng đã thực sự quay về và đạt điều kiện nhập lại chưa?
4. Số tiền, số lượng và chứng từ cuối cùng có khớp không?

Nếu một người có thể tự đề nghị, tự duyệt, tự xác nhận nhận hàng và tự sửa số đối chiếu, toàn bộ vòng kiểm tra có thể chỉ xác nhận lại lời của chính họ. Phân tách nhiệm vụ nhằm tạo các bằng chứng độc lập, không chỉ thêm một nút “Duyệt”.

**Phân tách nhiệm vụ** là cách bố trí để những hành động có khả năng che giấu sai sót không nằm trọn trong cùng một người. **Quyền tối thiểu** là chỉ cấp những hành động và phạm vi thật sự cần cho nhiệm vụ. Hai nguyên tắc bổ trợ nhau: một người có ít quyền nhưng vẫn được duyệt đề nghị của chính mình thì mô hình vẫn sai.

Cần tách cả danh tính con người khỏi tài khoản hệ thống. Dịch vụ tích hợp có thể gửi lệnh hoàn đã được duyệt, nhưng không được tự tạo bằng chứng phê duyệt thay người có thẩm quyền.

## 2. Năng lực nghiệp vụ và nguồn xác nhận

Năm hệ thống có thể cùng hiển thị một đơn hàng, nhưng không cùng sở hữu mọi sự thật của đơn đó.

| Hệ thống | Năng lực chính trong tình huống | Nguồn xác nhận cho | Không được suy ra chỉ từ hệ thống này |
|---|---|---|---|
| CRM | Quản lý khách và cơ hội | Khách, cơ hội, lịch sử hỗ trợ | Tiền đã hoàn thành công hoặc hàng đã nhập lại |
| Bán hàng | Xác định nghĩa vụ với khách, quản lý đơn và trả hàng | Dòng đơn, yêu cầu trả, khoản hoàn được đề nghị | Giao dịch cổng đã hoàn tất chỉ vì yêu cầu đã được gửi |
| Kho | Giữ, xuất, tiếp nhận và kiểm hàng | Số lượng thực giữ, thực xuất, thực nhập đạt | Giá trị hoàn tiền hoặc quyền chi tiền |
| Cổng thanh toán | Xác nhận thu và hoàn | Trạng thái giao dịch tiền tại cổng | Hàng thực tế đã quay về hoặc chứng từ ERP đã đầy đủ |
| ERP | Chứng từ, công nợ và sổ đối chiếu | Chứng từ đã ghi nhận, số dư theo sổ | Giao dịch tiền có thật nếu không có bằng chứng từ cổng |

BA cần ghi rõ từng ranh giới. Ví dụ, kế toán có thể phát hiện thiếu phiếu nhập khi đối chiếu, nhưng không được “sửa cho khớp” bằng cách tự xác nhận kho đã nhận hàng. Kho phải kiểm tra thực tế và tạo bằng chứng trong phạm vi trách nhiệm của mình.

Một hệ thống hiển thị trạng thái tổng hợp phải giữ được nguồn, thời điểm cập nhật và mã liên kết. “Đã hoàn” trong CRM không được ghi đè trạng thái “Đang xử lý” của giao dịch tại cổng.

## 3. Tách bốn loại quyền thành điều kiện kiểm tra được

### 3.1. Đề nghị không phải phê duyệt

Người bán được tạo yêu cầu trả hàng cho cửa hàng mình phụ trách. Yêu cầu phải gắn với đơn và dòng hàng cụ thể, nêu lý do, số lượng, số tiền, chứng từ và người đề nghị.

Người đề nghị không được duyệt chính yêu cầu ấy, kể cả khi người đó đồng thời có vai trò quản lý. Đây là ràng buộc trên **từng giao dịch**, không chỉ là việc cấm gán hai tên vai trò cho một tài khoản.

Nếu trưởng bộ phận vừa là người đề nghị, hệ thống phải đưa yêu cầu tới người thay thế có thẩm quyền hợp lệ theo quy định đã xác định. Không tự bỏ điều kiện phân tách và không tự coi bất kỳ người cấp cao nào cũng có quyền duyệt.

### 3.2. Duyệt nghiệp vụ không phải tự ghi giao dịch cổng

Người duyệt chấp thuận một khoản cụ thể, trong phạm vi được giao, tại thời điểm quyền còn hiệu lực. Sau đó, dịch vụ thanh toán mới thực thi yêu cầu đã được duyệt.

Khi số tiền, đơn nguồn hoặc đối tượng nhận tiền thay đổi, phê duyệt cũ không còn bao phủ nội dung mới. Yêu cầu phải được kiểm tra và phê duyệt lại. Không cho phép sửa khoản hoàn sau duyệt rồi giữ nguyên dấu duyệt.

### 3.3. Thực nhận hàng không phải xác định số tiền hoàn

Nhân viên kho xác nhận số lượng thực nhận và kết quả kiểm hàng tại kho được giao. Chỉ số lượng đạt mới được cộng vào tồn đạt theo tình huống này.

Kho không tự sửa giá hoàn và không tạo giao dịch tiền. Nếu cần sửa một ghi nhận kho sai, phải có nghiệp vụ điều chỉnh riêng, lý do, người có thẩm quyền và dấu vết trước/sau. Không sửa âm thầm phiếu cũ để che mất sai lệch.

### 3.4. Đối chiếu không phải sửa nguồn

Kế toán đối chiếu độc lập giữa đơn, chứng từ kho, bằng chứng thu/hoàn và chứng từ ERP. Một chênh lệch tạo ra việc cần xử lý, không tạo ra quyền sửa mọi nguồn dữ liệu.

Nếu có người thao tác thanh toán thủ công, người đó không được đồng thời tự xác nhận kết quả đối chiếu cho giao dịch mình vừa thao tác. Việc lập chứng từ điều chỉnh ERP cũng phải tuân theo quyền riêng; quyền đọc và xuất bảng đối chiếu không mặc nhiên bao gồm quyền ghi sổ hay đảo chứng từ.

### Ma trận quyền tối thiểu

| Chủ thể | Được làm | Phạm vi và điều kiện | Phải từ chối | Bằng chứng cần lưu |
|---|---|---|---|---|
| Bán hàng | Lập đề nghị trả/hoàn | Đơn thuộc cửa hàng phụ trách; tham chiếu đúng dòng | Duyệt chính đề nghị; tự ghi giao dịch cổng | Người tạo, đơn/dòng, số tiền, chứng từ |
| Kho | Xác nhận nhận, kiểm và nhập hàng đạt | Đúng kho được giao, đúng lượng thực tế | Tăng tồn chỉ vì hoàn đã duyệt; sửa giá hoàn | Phiếu nhận, kiểm hàng, số lượng đạt, người xác nhận |
| Người duyệt | Chấp thuận hoặc từ chối | Đúng cấp tiền, đúng đơn vị, quyền còn hiệu lực; khác người đề nghị | Duyệt ngoài phạm vi, hết hạn hoặc tự duyệt | Phiên bản quyền/ủy quyền, thời điểm, nội dung đã duyệt |
| Dịch vụ thanh toán | Gửi lệnh hoàn, nhận kết quả | Yêu cầu đã duyệt còn hiệu lực; mã chống lặp ổn định | Ghi nhận thành công chỉ vì đã gửi; tạo lệnh mới khi chưa rõ kết quả | Mã yêu cầu, mã giao dịch, phản hồi và sự kiện cổng |
| Kế toán đối chiếu | Đọc, so khớp, ghi nhận chênh lệch, xuất bảng kê | Đơn vị được phân quyền; độc lập với việc tạo giao dịch nguồn cần kiểm tra | Sửa giao dịch nguồn để làm khớp; xuất dữ liệu đơn vị khác | Bộ lọc, mã chứng từ, nguồn đối chiếu, lịch sử xuất |
| Người được giao điều chỉnh ERP | Lập chứng từ điều chỉnh có căn cứ | Theo quyền riêng và quy trình kiểm soát đã thống nhất | Xóa lịch sử nguồn hoặc dùng quyền đối chiếu thay quyền ghi sổ | Chứng từ điều chỉnh, lý do, tham chiếu và phê duyệt cần thiết |

Ma trận này là một phương án đặc tả cho bài học, không phải lý do tự tạo thêm quyền rộng. Khi khảo sát thực tế, BA phải xác nhận chủ thể được giao vai trò thực thi thanh toán và vai trò điều chỉnh ERP, thay vì để hai ô đó bị ngầm giao cho “kế toán”.

## 4. Quy tắc phê duyệt phải có thứ tự

Một bảng phân cấp chỉ dựa vào số tiền là chưa đủ. Với dữ liệu giả lập của bài học, dùng trình tự sau:

1. Kiểm tra số tiền phải là **số nguyên dương**, đơn vị đồng.
2. Nếu số tiền hợp lệ nhưng thiếu chứng từ, trả lại để bổ sung **trước khi chọn cấp duyệt**.
3. Với phiếu hợp lệ và đủ chứng từ: dưới 20.000.000 đồng do trưởng bộ phận duyệt; từ 20.000.000 đồng do giám đốc duyệt.
4. Kiểm tra đúng người, đúng phạm vi, quyền còn hiệu lực và người duyệt khác người đề nghị.
5. Chỉ gửi lệnh thanh toán khi nội dung còn trùng với phiên bản đã duyệt và các điều kiện thực thi khác đã đạt.

Có thể mô tả phần chọn cấp bằng bảng quyết định kiểu DMN dưới đây. Đây là bảng quy tắc nghiệp vụ, không phải một tệp DMN thực thi.

| Số tiền là số nguyên dương? | Đủ chứng từ? | Khoảng số tiền | Kết quả |
|---|---|---|---|
| Không | Bất kỳ | Không xét | Từ chối dữ liệu; không chọn cấp duyệt |
| Có | Không | Bất kỳ | Trả lại bổ sung; chưa chọn cấp duyệt |
| Có | Có | Nhỏ hơn 20.000.000 | Chọn cấp trưởng bộ phận |
| Có | Có | Từ 20.000.000 trở lên | Chọn cấp giám đốc |

Các hàng không chồng lấn. Phiếu 20.000.000 đồng thuộc cấp giám đốc, không thuộc cả hai cấp. Phiếu 25.000.000 đồng thiếu chứng từ vẫn trả lại bổ sung, chưa chuyển giám đốc. Phiếu 0 đồng không trở thành hợp lệ chỉ vì có chứng từ.

**Chọn cấp** khác với **xác định một người đủ quyền**. Sau khi chọn được cấp trưởng bộ phận, hệ thống vẫn phải kiểm tra đơn vị, phạm vi ủy quyền, thời hạn và danh tính người đề nghị.

Riêng hoàn tiền còn phải kiểm tra hạn mức được phép hoàn theo nghĩa vụ với khách và các khoản đã hoàn/đang xử lý. Chặn việc vượt số tiền cho phép không thay thế các kiểm tra chứng từ và phân tách nhiệm vụ.

## 5. Mô hình trạng thái và dấu vết kiểm soát

Không dùng một ô “Đã xử lý” cho tất cả các bước. Một chuỗi trạng thái tối thiểu của yêu cầu hoàn có thể là:

```mermaid
flowchart TD
    A["Đề nghị"] --> B{"Số tiền nguyên dương?"}
    B -->|Không| X["Từ chối dữ liệu"]
    B -->|Có| C{"Đủ chứng từ?"}
    C -->|Không| D["Trả lại bổ sung"]
    D --> A
    C -->|Có| E["Chọn cấp và kiểm tra thẩm quyền"]
    E --> F{"Đủ quyền và khác người đề nghị?"}
    F -->|Không| G["Chặn duyệt, xử lý phân công"]
    F -->|Có| H["Chờ quyết định"]
    H -->|Từ chối| I["Không được thực thi"]
    H -->|Chấp thuận| J["Đã duyệt"]
    J --> K["Gửi lệnh theo mã yêu cầu duy nhất"]
    K --> L["Đang chờ kết quả cổng"]
    L -->|Xác nhận thành công| M["Hoàn thành công"]
    L -->|Xác nhận thất bại| N["Thất bại, xác minh trước khi xử lý tiếp"]
    M --> O["Chờ đối chiếu"]
    O --> P["Khớp hoặc có chênh lệch cần xử lý"]
```

Không có phản hồi chưa có nghĩa là thất bại. Khi kết quả chưa rõ, giữ trạng thái chờ và tra giao dịch nguồn; không tạo một khoản hoàn kinh tế thứ hai. Nếu cơ chế tích hợp cho phép gửi lại, việc gửi lại phải gắn cùng yêu cầu và cùng cơ chế chống lặp đã thỏa thuận.

Trạng thái kho, tiền và sổ là ba trục riêng:

- Hàng nhập đạt chưa chứng minh tiền đã hoàn.
- Hoàn đã duyệt chưa chứng minh lệnh đã được cổng chấp nhận.
- Cổng xác nhận hoàn chưa chứng minh ERP đã ghi đủ chứng từ.
- Đối chiếu khớp phải dựa vào các nguồn cần thiết, không chỉ dựa vào trạng thái tổng hợp của bán hàng.

### Một bản ghi quyết định cần gì?

| Nhóm | Trường hoặc bằng chứng |
|---|---|
| Đối tượng | Mã đơn, dòng đơn, yêu cầu trả/hoàn, đơn vị và cửa hàng/kho |
| Nội dung | Số lượng, số tiền nguyên đồng, lý do, phiên bản nội dung và chứng từ |
| Trách nhiệm | Người đề nghị, người xác nhận kho, người duyệt, chủ thể thực thi, người đối chiếu |
| Thẩm quyền | Cấp duyệt, phạm vi, phiên bản ủy quyền, thời hạn và thời điểm kiểm tra |
| Tiền | Giao dịch thu nguồn, mã hoàn tại cổng, trạng thái và bằng chứng kết quả |
| Chống lặp | Mã yêu cầu nghiệp vụ, mã sự kiện nguồn, lịch sử lần nhận/lần thử |
| Kiểm soát | Kết quả cho phép/từ chối, lý do, thời điểm, người xử lý chênh lệch |

Ghi cả lần thao tác bị từ chối để chứng minh kiểm soát đã hoạt động. Không ghi đè lịch sử khi người xử lý đổi vai trò hoặc khi quy tắc phân cấp được sửa sau đó.

## 6. Thực hành: một đơn hàng qua năm hệ thống

### 6.1. Dữ kiện

Tất cả dữ kiện dưới đây là giả lập. Cùng ngày, theo giờ Việt Nam. Bỏ qua phí, thuế và chiết khấu. Mỗi bộ hàng X có giá 450.000 đồng.

| Mốc | Dữ kiện và mã tham chiếu |
|---|---|
| 08:55 | CRM có khách KH8, cơ hội CH42 được chấp nhận |
| 09:00 | Bán hàng tạo DH42 từ CH42; dòng L1 gồm 2 bộ, giữ đến 09:15 |
| 09:01 | Kho đầu ngày có 3 bộ đạt; GH42 giữ 2 bộ cho DH42 |
| 09:05–09:06 | Cổng xác nhận thu 900.000 đồng bằng GD42, sự kiện E7; E7 được gửi lại lúc 09:06 |
| 10:00–11:00 | PX42 xuất 2 bộ cho L1; khách xác nhận nhận đủ lúc 11:00 |
| 11:02 | ERP có HD42 ghi 900.000 đồng phải thu và PT42 đối trừ số đã thu |
| 15:00 | TR42 ghi khách trả 1 bộ; kho tiếp nhận NK42, kiểm đạt rồi nhập lại |
| 15:30 | DC42 giảm nghĩa vụ khách 450.000 đồng; HT42 tại cổng xác nhận hoàn đủ khoản này |

Quyền nghiệp vụ bắt buộc:

- Bán hàng xác định nghĩa vụ với khách, nhưng không được tự ghi giao dịch cổng.
- Kho xác nhận hàng thực nhận tại kho được giao.
- Mỗi yêu cầu hoàn có người duyệt khác người đề nghị, đúng phạm vi và còn hiệu lực ủy quyền.
- Kế toán đối chiếu độc lập.
- Áp dụng trình tự kiểm tra tiền, chứng từ và cấp duyệt ở mục 4.

Không giả định thời điểm cụ thể của thao tác phê duyệt vì đề chỉ cho mốc kết quả. Nhật ký phải chứng minh phê duyệt hợp lệ có trước lệnh hoàn.

### 6.2. Đầu ra cần nộp

1. Ma trận quyền theo hành động, phạm vi và bằng chứng cho DH42. Tách quyền ghi chứng từ ERP khỏi quyền chỉ đọc/xuất đối chiếu.
2. Bảng nối KH8, CH42, DH42/L1, GH42, PX42, TR42, NK42, GD42/E7, HT42 và các chứng từ ERP.
3. Nhật ký quyết định cho việc nhận E7 lần hai, xác nhận NK42, duyệt khoản 450.000 đồng, gửi hoàn và đóng đối chiếu. Chỉ rõ nguồn xác nhận mỗi quyết định.
4. Bảng trạng thái kho, tiền và sổ tại 09:06, 11:02, 15:30. Phân biệt sự thật nguồn với trạng thái chưa được cung cấp.
5. Kết quả của bốn phép thử quyền: người đề nghị tự duyệt; người duyệt hết hạn; nhân viên kho sửa giá hoàn; kế toán xuất dữ liệu đơn vị khác.

### 6.3. Nhánh độc lập: thu đến sau khi mất hàng

Lặp lại từ 09:01, không mang các kết quả sau đó của nhánh chính sang nhánh này. Không có E7 trước hạn; 09:15 kho giải phóng giữ hàng, 09:16 hàng bán hết cho người khác; 09:18 mới nhận kết quả thu 900.000 đồng. Chính sách không cho bán âm và không chờ bổ sung hàng.

Hãy xác định:

- Ai xác minh giao dịch thu, ai quyết định xử lý nghĩa vụ với khách, ai đề nghị và ai duyệt hoàn.
- Bằng chứng nào ngăn người bán tự đánh dấu tiền đã hoàn.
- Ai thông báo cho khách và được phép nói gì khi hoàn vẫn đang chờ.
- Điều kiện nào mới cho phép đóng vụ việc với tiền ròng bằng 0.

### 6.4. Ca chống hoàn trùng, độc lập với DH42

Một đơn hàng giá trị 900.000 đồng có hai yêu cầu hoàn: lần đầu 300.000 đồng, lần thứ hai 200.000 đồng. Yêu cầu thứ hai được gửi trùng. Không cộng ca này vào khoản trả một bộ 450.000 đồng của DH42.

Giả định hai yêu cầu gốc hợp lệ, đủ chứng từ, được duyệt đúng quyền và cuối cùng hoàn thành công. Bản gửi trùng của yêu cầu thứ hai giữ cùng định danh nghiệp vụ.

Hãy xác định số lần hoàn kinh tế, tiền hoàn lũy kế, tiền thu ròng và điều kiện để từ chối phát sinh một lệnh hoàn mới. Chỉ ra vì sao chống trùng sự kiện và chống trùng yêu cầu là hai kiểm soát khác nhau.

## 7. Tự đối chiếu

### 7.1. Đáp án kiểm soát cho nhánh chính

Bảng nối mã không cần thay mọi mã nguồn bằng một mã chung. Cần giữ quan hệ để đi từ một kết quả tiền về đúng đơn, dòng hàng và bằng chứng thực hiện.

| Đối tượng liên kết | Quan hệ cần giữ |
|---|---|
| KH8 → CH42 → DH42 | Khách, cơ hội và đơn phát sinh |
| DH42 / L1 → GH42, PX42 | Dòng được giữ và xuất 2 bộ |
| DH42 / L1 → TR42 → NK42 | Một bộ trả và bằng chứng thực nhận đạt |
| DH42 → GD42 / E7 | Khoản thu 900.000 đồng và sự kiện xác nhận |
| TR42 → HT42 | Khoản hoàn 450.000 đồng, tham chiếu giao dịch thu nguồn |
| DH42 → HD42, PT42 | Nghĩa vụ ban đầu và đối trừ tiền đã thu |
| TR42 → DC42 | Chứng từ giảm nghĩa vụ khách 450.000 đồng |

Đề không cung cấp mã riêng của yêu cầu phê duyệt. Có thể dùng TR42 để truy về hồ sơ trả hàng, nhưng đặc tả phải yêu cầu định danh riêng cho từng yêu cầu hoàn khi một hồ sơ có nhiều khoản. Không giả vờ rằng mã yêu cầu chưa được cho đã là chứng từ thực tế.

Các quyết định trọng yếu:

| Tình huống | Quyết định đúng | Bằng chứng |
|---|---|---|
| E7 đến lần hai | Ghi nhận lần nhận lại, không tạo khoản thu hay PT thứ hai | Cùng nguồn cổng, GD42 và E7 |
| Kho nhận một bộ | Chỉ nhập đạt sau xác nhận thực nhận và kiểm đạt | NK42, liên kết L1/TR42, số lượng 1 |
| Chọn cấp duyệt khoản 450.000 đồng | Sau kiểm tra tiền và đủ chứng từ, chọn trưởng bộ phận | Số tiền, bộ chứng từ, phiên bản quy tắc |
| Chọn người duyệt | Người có quyền đúng phạm vi, còn hiệu lực, khác người đề nghị | Danh tính, ủy quyền và thời điểm duyệt |
| Thực thi HT42 | Chỉ thực thi nội dung đã duyệt; người bán không ghi trực tiếp giao dịch cổng | Hồ sơ duyệt, lệnh hoàn và phản hồi cổng |
| Đóng đối chiếu | Chỉ xác nhận khớp sau khi so đủ nguồn | GD42, HT42, PX42, NK42, HD42/PT42/DC42 |

Số tiền hợp lệ không tự chứng minh chứng từ đã đủ. Vì đề không liệt kê toàn bộ hồ sơ phê duyệt, đáp án cần nêu **điều kiện phải chứng minh**, không tự bịa tên người hay giờ duyệt.

### 7.2. Trạng thái có thể kết luận từ dữ kiện

| Mốc | Kho | Tiền tại cổng | Nghĩa vụ và sổ |
|---|---|---|---|
| 09:06 | Vật lý 3; đang giữ 2; khả dụng 1 | Thu 900.000, chưa có hoàn; E7 lặp không làm tăng tiền | Đơn 2 bộ trị giá 900.000; chưa có dữ kiện ERP ghi HD42/PT42 ở mốc này |
| 11:02 | Vật lý đạt 1; giữ 0; khả dụng 1 | Thu 900.000, chưa hoàn | HD42 ghi phải thu 900.000, PT42 đối trừ đủ; công nợ bằng 0 |
| 15:30 | Vật lý đạt 2; giữ 0; khả dụng 2 | Thu 900.000, hoàn 450.000; tiền thu ròng 450.000 | DC42 giảm nghĩa vụ 450.000; đã hoàn đủ; công nợ bằng 0 |

Ở mốc cuối, lượng bán ròng là 2 − 1 = 1 bộ. Tồn đạt là 3 − 2 + 1 = 2 bộ. Nghĩa vụ ròng và tiền thu ròng đều là 450.000 đồng.

Sau PT42, công nợ đã bằng 0. DC42 giảm nghĩa vụ tạo khoản cần hoàn cho khách; khi hoàn đủ và được ghi nhận/đối chiếu đúng, công nợ trở lại 0. Không lấy DC42 làm khoản phải thu dương mới.

Dữ kiện không cho biết CRM đã đồng bộ lúc nào. Vì vậy có thể yêu cầu CRM hiển thị trạng thái hỗ trợ theo nguồn, nhưng không được khẳng định CRM đã cập nhật tại từng mốc khi chưa có bằng chứng.

### 7.3. Kết quả thử quyền

Cả bốn hành động ở mục 6.2 đều phải bị chặn:

- Có vai trò quản lý không xóa điều kiện “khác người đề nghị”.
- Đúng chức danh nhưng ủy quyền hết hạn vẫn không đủ quyền.
- Quyền xác nhận kho không bao gồm sửa số tiền hoàn.
- Quyền xuất bảng kê chỉ áp dụng trong đơn vị được phân quyền.

Hệ thống nên trả lý do nghiệp vụ rõ ràng và lưu lần bị chặn. Không chỉ ẩn nút trên giao diện; cùng điều kiện phải được kiểm tra khi thao tác đi qua luồng tích hợp.

### 7.4. Nhánh thu muộn

Lúc 09:18 có bằng chứng thu 900.000 đồng nhưng không còn hàng được phép giao. Không khôi phục giữ hàng đã hết hạn, không xuất âm, không sửa giao dịch thu thành “chưa thu”.

Một phân công đáp ứng kiểm soát:

1. Kế toán đối chiếu độc lập xác minh GD42 và bằng chứng từ cổng; kho xác nhận đã hết hàng.
2. Bán hàng ghi nhận không thể hoàn thành nghĩa vụ theo chính sách, tạo đề nghị hoàn đủ với mã riêng.
3. Người đủ thẩm quyền khác người đề nghị duyệt sau các bước kiểm tra. Khoản 900.000 đồng thuộc cấp trưởng bộ phận khi phiếu hợp lệ và đủ chứng từ.
4. Dịch vụ thanh toán thực thi một yêu cầu hoàn có kiểm soát và theo dõi đến kết quả cuối.
5. Bán hàng hoặc nhân viên hỗ trợ được giao thông báo cho khách rằng đơn không thể giao và khoản hoàn đang xử lý. Chỉ báo “đã hoàn” sau xác nhận thành công của cổng.
6. Kế toán đối chiếu khoản thu, khoản hoàn và chứng từ liên quan; chỉ kết luận tiền ròng bằng 0 sau khi hoàn được xác nhận.

Đây là thiết kế phân công cho bài tập, không phải dữ kiện đã có tên người thực hiện. Trách nhiệm thông báo cần được ghi thành vai trò rõ ràng, tránh để khách tự phát hiện vấn đề.

### 7.5. Ca hai khoản hoàn và bản gửi trùng

Có **hai khoản hoàn kinh tế**, không phải ba:

- Khoản thứ nhất: 300.000 đồng.
- Khoản thứ hai: 200.000 đồng; bản gửi lại là cùng yêu cầu, không phải khoản mới.
- Hoàn lũy kế: 300.000 + 200.000 = 500.000 đồng.
- Tiền thu ròng: 900.000 − 500.000 = 400.000 đồng.

Các con số cuối chỉ đúng theo giả định cả hai khoản đã thành công. Khi khoản thứ hai còn chờ, phải trình bày riêng tiền hoàn đã xác nhận và số tiền đang xử lý, đồng thời giữ phần đang xử lý khỏi bị sử dụng để tạo yêu cầu vượt hạn mức.

Chống trùng sự kiện ngăn một thông báo từ cổng bị ghi nhận nhiều lần. Chống trùng yêu cầu ngăn cùng một ý định hoàn tạo nhiều lệnh hoặc nhiều khoản tiền. Chỉ kiểm tra mã sự kiện không đủ nếu hai lần gửi cùng một yêu cầu lại tạo ra hai mã giao dịch khác nhau.

Nếu CRM báo đã hoàn nhưng cổng còn chờ, nhân viên hỗ trợ tra HT42 tại cổng; kế toán giữ dòng chờ đối chiếu. Không phát sinh lệnh thứ hai chỉ để làm trạng thái CRM “đúng”.

## 8. Chuyển thành tiêu chí nghiệm thu và thước đo

### Tiêu chí nghiệm thu gợi ý

- **Với** phiếu có số tiền không phải số nguyên dương, **khi** gửi duyệt, **thì** hệ thống từ chối dữ liệu và chưa chọn cấp duyệt.
- **Với** phiếu hợp lệ về tiền nhưng thiếu chứng từ, **khi** gửi duyệt, **thì** trả lại bổ sung, dù số tiền ở cấp trưởng bộ phận hay giám đốc.
- **Với** phiếu đủ điều kiện trị giá đúng 20.000.000 đồng, **khi** xác định cấp duyệt, **thì** chọn giám đốc.
- **Với** người duyệt đồng thời là người đề nghị, **khi** chấp thuận, **thì** thao tác bị chặn dù vai trò và hạn mức phù hợp.
- **Với** nội dung hoàn đã duyệt, **khi** số tiền bị thay đổi, **thì** phê duyệt cũ không cho phép thực thi nội dung mới.
- **Với** E7 đã xử lý, **khi** E7 được nhận lại, **thì** không tăng tiền thu và không sinh thêm phiếu thu.
- **Với** cùng yêu cầu hoàn gửi lại, **khi** xử lý, **thì** truy về kết quả/lần xử lý hiện có, không tạo thêm khoản hoàn.
- **Với** cổng đang chờ, **khi** đối chiếu, **thì** giữ trạng thái chưa kết luận và không xác nhận đã hoàn chỉ từ CRM.
- **Với** kế toán đơn vị A, **khi** xuất bảng kê đơn vị B, **thì** từ chối và lưu dấu vết.

### Đo thời gian chờ

Tách các khoảng chờ để biết lỗi nằm ở đâu:

| Chỉ số | Điểm đầu | Điểm cuối |
|---|---|---|
| Chờ bổ sung | Trả lại vì thiếu chứng từ | Nộp lại đủ chứng từ |
| Chờ duyệt | Phiên bản hợp lệ, đủ hồ sơ được đưa vào hàng chờ duyệt | Quyết định duyệt/từ chối của người đủ quyền |
| Chờ kết quả hoàn | Lệnh hoàn được gửi theo cơ chế đã thống nhất | Cổng xác nhận kết quả cuối |
| Chờ đối chiếu | Có đủ bằng chứng nguồn để đối chiếu | Người độc lập kết luận khớp hoặc mở chênh lệch |

Ghi rõ thời gian lịch hay giờ làm việc, cách xử lý nộp lại và hồ sơ còn mở. Không lấy thời gian chờ chứng từ để kết luận người duyệt chậm. Tình huống DH42 không có mốc gửi hồ sơ và duyệt nên **không đủ dữ liệu để tính thời gian chờ duyệt**; khoảng 15:00–15:30 không mặc nhiên là thời gian duyệt.

### Đo tỷ lệ sai cấp

Chốt trước đơn vị đo, ví dụ mỗi phiên bản phiếu đủ điều kiện được đưa vào hàng chờ duyệt tính một lần:

**Tỷ lệ sai cấp = số phiên bản được chuyển vào sai cấp / tổng số phiên bản đủ điều kiện được chuyển vào hàng chờ duyệt × 100%.**

Sai cấp được xác định theo số tiền và phiên bản quy tắc có hiệu lực tại thời điểm định tuyến. Phiếu thiếu chứng từ bị chuyển đi là lỗi vượt cổng kiểm tra; theo dõi riêng, không gộp tùy tiện để làm thay đổi mẫu số.

Đúng cấp nhưng người duyệt hết hạn, sai đơn vị hoặc tự duyệt vẫn là vi phạm thẩm quyền. Theo dõi các lỗi này riêng với tỷ lệ sai cấp. Bổ sung số lần chặn tự duyệt, số khoản hoàn trùng thực tế, số chênh lệch chưa đóng và thời gian tồn đọng để đánh giá giá trị sau thay đổi.

## 9. Danh sách kiểm tra của BA

Trước khi bàn giao đặc tả, tự hỏi:

- Mỗi trạng thái có nguồn xác nhận và mã truy vết không?
- Đã tách quyền đề nghị, duyệt, xác nhận kho, thực thi tiền và đối chiếu chưa?
- Có kiểm tra quan hệ giữa hai người trên từng yêu cầu, không chỉ tên vai trò không?
- Có phạm vi cửa hàng, kho, đơn vị và thời hạn ủy quyền không?
- Tiền nguyên dương và chứng từ đã được kiểm tra trước khi chọn cấp chưa?
- Có phân biệt “đã duyệt”, “đã gửi”, “thành công tại cổng” và “đã đối chiếu” không?
- Có giữ yêu cầu đang chờ để ngăn hoàn vượt hoặc hoàn lặp không?
- Khi sai lệch xuất hiện, ai sửa nguồn, ai kiểm tra lại và ai thông báo cho khách?
- Bài kiểm thử có cả hành động phải từ chối và bằng chứng sau từ chối không?

Một hồ sơ BA tốt không chỉ có sơ đồ đẹp. Nó cho người triển khai biết chính xác hành động nào được phép, cho người nghiệm thu biết phải kiểm tra gì và cho người vận hành biết phải làm gì khi các hệ thống chưa cùng một trạng thái.

