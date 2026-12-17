# Quản lý thực hiện một phần và khối lượng còn lại

> **Trọng tâm bài học:** Quản lý phần thực hiện có hiệu lực và phần còn lại trên từng dòng dịch vụ bằng sổ khối lượng `P/E/W/H/U`, thay vì suy ra tiến độ từ một nhãn trạng thái. **Nguyên tắc cốt lõi:** Mỗi đơn vị chỉ thuộc một nhóm khối lượng và có tối đa một chủ giữ chỗ hiệu lực; bàn giao, gửi lặp hoặc sửa sai phải bảo toàn khối lượng, nguồn gốc và nghĩa vụ phí từng bên.

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân biệt hồ sơ, lịch, lượt, dòng yêu cầu, phần việc, xác nhận, đầu ra và khoản phí trong một luồng điều phối hành chính.
2. Tính `R = P - E - W = H + U` và kiểm chứng mọi đơn vị chỉ xuất hiện trong một nhóm khối lượng.
3. Mô tả điểm chuyển quyền khi bàn giao; xác định bên được xác nhận trong lúc chờ nhận và sau khi nhận.
4. Thiết kế quy tắc từ chối gửi lặp, xử lý xung đột và sửa một phần xác nhận mà không xóa lịch sử hợp lệ.
5. Đối chiếu phí thuần, nghĩa vụ từng bên, thu ròng và phải thu sau một quyết định sửa sai hoặc rút phần còn lại.
6. Viết tiêu chí nghiệm thu cho đóng nghiệp vụ, phân quyền tối thiểu và ba loại dấu vết: khối lượng, nguồn gốc và audit.

## 1. Vì sao một trạng thái “đang làm” là chưa đủ?

Trong điều phối dịch vụ của cơ sở y tế, một dòng yêu cầu có thể được thực hiện thành nhiều đợt và bởi nhiều bộ phận. Có phần đã được xác nhận, phần đang được giữ chỗ để xử lý, phần chưa giao cho ai và phần đã được rút khỏi nhu cầu. Nếu chỉ ghi “đang làm”, người tiếp nhận không biết còn bao nhiêu; bộ phận sau có thể nhận trùng phần việc; thu ngân có thể tính tiền theo toàn bộ phạm vi được duyệt dù mới có một phần thực hiện hợp lệ.

Bài học thuộc phạm vi vận hành: từ lịch, tiếp nhận, lượt, yêu cầu dịch vụ tới bàn giao kết quả hành chính và đối soát phí. Trọng tâm là các quy tắc nghiệp vụ bổ sung cho nền tảng BA đã học ở BUSINESS_ANALYSIS, không lặp lại phương pháp viết yêu cầu chung.

**Ranh giới:** Toàn bộ mã, tổ chức, khối lượng, giá và cơ chế chia phí dưới đây đều giả lập. Ví dụ sử dụng dịch vụ số hóa bộ chứng từ hành chính, không mô tả thực hiện dịch vụ lâm sàng, không dùng đơn vị liều và không hướng dẫn chẩn đoán hay điều trị. Các công thức là mô hình nghiệp vụ đề xuất cho tình huống học tập, không phải quy định thanh toán y tế hoặc quy tắc bắt buộc của một tiêu chuẩn.

Sau bài học, người học cần phân biệt được phạm vi được duyệt với khối lượng thực hiện, thiết lập cách tính phần còn lại không đếm trùng, mô tả bàn giao phần chưa làm và xác định ảnh hưởng của một xác nhận sai đến phí từng bên.

## 2. Phân biệt đúng các đối tượng trước khi đếm

| Đối tượng | Câu hỏi mà đối tượng trả lời | Không được suy ra trực tiếp |
|---|---|---|
| Hồ sơ định danh | Dịch vụ liên quan tới chủ thể nào? | Có hồ sơ không có nghĩa đã có lượt hoặc đã thực hiện dịch vụ |
| Lịch hẹn | Dự kiến làm khi nào, ở đâu? | Đã đặt lịch không phải đã hoàn thành hoặc phát sinh phí thực hiện |
| Lượt tiếp nhận | Đợt phục vụ hành chính nào đang được quản lý? | Đóng lượt không tự đóng mọi dòng dịch vụ hoặc mọi khoản phải thu |
| Yêu cầu dịch vụ, dòng yêu cầu | Phạm vi nào được đề nghị và được duyệt? | Được duyệt không có nghĩa toàn bộ đã thực hiện |
| Phần việc điều phối | Ai đang chịu trách nhiệm cho phần nào? | Được giao hay giữ chỗ không phải bằng chứng hoàn thành |
| Xác nhận thực hiện | Phần nào đã có bằng chứng và được người có quyền xác nhận? | Bản ghi nháp hoặc thông điệp đã nhận không đương nhiên là xác nhận hợp lệ |
| Đầu ra hành chính | Tệp, biên bản hoặc gói bàn giao nào chứng minh phần việc? | Sửa phiên bản đầu ra không tự tạo thêm một lần thực hiện |
| Khoản phí, phân bổ người trả, thu/hoàn | Ai có nghĩa vụ trả bao nhiêu và đã trả bao nhiêu? | Đã thu tiền không chứng minh khối lượng đã thực hiện |

Trong ca giả lập, các đối tượng có mã riêng: hồ sơ `HS-DEMO-51`, lịch `LH-DEMO-51`, lượt `LT-DEMO-51`, yêu cầu `YC-SH-51`, dòng `DL-01`. Các mã này liên kết để truy vết, không thay thế nhau. Chuyển lịch không tạo lại `DL-01`; sửa nhãn đầu ra không tạo lại xác nhận thực hiện; hủy phần còn lại không xóa những chứng từ đã bàn giao hợp lệ.

## 3. Từ điển khối lượng và các đẳng thức bảo toàn

### 3.1. Chọn đúng dòng và đơn vị

Đếm trên **một dòng dịch vụ, một đơn vị tính và một phiên bản phạm vi được duyệt**. Trong ví dụ, một đơn vị là **một bộ chứng từ hành chính được số hóa và bàn giao**, mỗi bộ có mã riêng để tránh hai bộ phận nhận cùng một phần việc. Dòng có 10 bộ là 10 đơn vị đếm nguyên; không có nửa bộ trong mô hình này.

Không cộng “3 bộ chứng từ” với “2 lượt hỗ trợ hành chính” thành “5 dịch vụ đã làm”. Báo cáo nhiều loại dịch vụ phải tách theo dòng và đơn vị hoặc dùng một chỉ số đã định nghĩa khác, không cộng cơ học các đại lượng không tương thích. Quy tắc giá và quy tắc đếm có thể khác nhau: một hợp đồng trọn gói không đương nhiên được chia tiền tuyến tính theo phần trăm khối lượng.

### 3.2. Năm đại lượng chính

| Ký hiệu | Tên | Định nghĩa trong bài |
|---|---|---|
| `P` | Phạm vi được duyệt | Tổng số đơn vị thuộc phạm vi đã được duyệt, giữ nguyên dấu vết các phần đã rút |
| `E` | Đã thực hiện xác nhận, còn hiệu lực | Số đơn vị có xác nhận hợp lệ, loại trừ phần đã được xác định ghi sai và vô hiệu hóa đúng thẩm quyền |
| `W` | Đã rút | Số đơn vị chưa thực hiện đã được duyệt rút, không còn trong nghĩa vụ tiếp tục thực hiện |
| `H` | Còn lại đang giữ chỗ | Số đơn vị chưa thực hiện có một quyền giữ chỗ điều phối còn hiệu lực |
| `U` | Còn lại chưa giữ chỗ | Số đơn vị chưa thực hiện, chưa rút và không có giữ chỗ còn hiệu lực |

Tổng khối lượng còn lại `R` được tính như sau:

```text
R = P - E - W
R = H + U
P = E + W + H + U
P, E, W, H, U, R >= 0
```

**Giữ chỗ là một phần của phần còn lại, không phải một loại hoàn thành.** Không tính `R = P - E - W - H` rồi gọi kết quả đó là “tổng còn lại”; kết quả ấy chỉ là `U`.

Mỗi đơn vị nằm trong đúng một nhóm chính: đã thực hiện xác nhận, đã rút, đang giữ chỗ, chưa giữ chỗ. Một đơn vị có thêm cờ “chờ đối soát” vẫn phải nằm trong một nhóm chính, tránh biến mất khỏi tổng. Chẳng hạn, phần mở lại sau sửa sai có thể thuộc `U` nhưng bị khóa giao lại trong lúc làm rõ. Vì vậy, `U` không luôn bằng “sẵn sàng giao ngay”. Nếu cần, hiển thị thêm số chưa giữ chỗ đang bị khóa và lý do; không trừ số đó khỏi `P`.

`E` là số có thể dùng làm căn cứ nghiệp vụ theo cơ chế xác nhận đã thống nhất, không phải tuyên bố rằng không có công việc thực tế nào khác đang diễn ra. Khi có báo cáo đã làm nhưng chưa đủ bằng chứng hoặc có tranh chấp, phải hiện cảnh báo và chặn giao lại phần liên quan; không để hệ thống tự động cử bộ phận khác làm lần nữa chỉ vì `E` chưa tăng.

### 3.3. Biến động phạm vi cần có phiên bản

Giả sử `P = 10`, đã làm `E = 6`, rút `W = 2`. Phần còn lại là 2. Không vừa giảm `P` từ 10 xuống 8 vừa giữ `W = 2`, vì sẽ khấu trừ phần rút hai lần.

Bài này chọn cách giữ phạm vi duyệt 10 và ghi sự kiện rút 2. Nếu tổ chức chọn cách trình bày “phạm vi đang có hiệu lực”, cần đặt tên riêng cho `P - W` và vẫn lưu được lịch sử phạm vi ban đầu. Không được thay đổi ý nghĩa cùng một cột giữa các màn hình.

Nếu duyệt bổ sung 3 bộ mới, tạo phiên bản phạm vi mới, nêu người duyệt, lý do, hiệu lực và liên kết 3 bộ bổ sung. `P` của phiên bản mới tăng tương ứng; đây không phải sửa ngầm số cũ. Nếu muốn khôi phục một phần đã rút, phải có phê duyệt và sự kiện khôi phục rõ ràng; không xóa sự kiện rút. Quy tắc thay đổi phạm vi không tự cho phép thay đơn giá của phần đã thực hiện.

## 4. Trạng thái tổng hợp không thay thế sổ khối lượng

Một dòng có thể mang nhãn tổng hợp để người dùng dễ đọc, nhưng nhãn phải được suy từ khối lượng và các chốt kiểm soát thay vì dùng để ghi đè sự thật.

| Điều kiện minh họa | Nhãn hiển thị nội bộ | Ý nghĩa |
|---|---|---|
| `E = 0`, `W = 0`, `R > 0` | Chưa có phần thực hiện được xác nhận | Có thể đã giao việc hoặc đang chờ xác nhận |
| `E > 0`, `R > 0` | Đã thực hiện một phần | Vẫn còn nghĩa vụ mở, dù đã có đầu ra của một phần |
| `R = 0`, `E = P`, `W = 0` | Đã thực hiện đủ phạm vi | Tất cả đơn vị được duyệt đã được xác nhận |
| `R = 0`, `E > 0`, `W > 0` | Đóng một phần, phần còn lại đã rút | Hết nghĩa vụ mở nhưng không phải thực hiện đủ phạm vi ban đầu |
| `R = 0`, `E = 0`, `W = P` | Rút toàn bộ trước thực hiện | Không có khối lượng thực hiện được tính trong mô hình |

Đây là nhãn nội bộ của tình huống, không phải tập mã chuẩn FHIR. “Đóng nghiệp vụ” và “đối soát tài chính xong” là hai chiều độc lập: có thể hết phần cần làm nhưng vẫn còn phải thu hoặc chờ hoàn tiền. Ngược lại, thu đủ tiền tạm ứng không làm cho dòng dịch vụ thành hoàn tất.

Một lệnh đóng cần kiểm tra ít nhất: `R = 0`, không còn giữ chỗ đang hoạt động, không có thông điệp thực hiện đang chờ phân xử và không có sai lệch khối lượng chưa giải quyết. Những chốt này không có nghĩa mọi bên đã thanh toán đủ.

## 5. Giao việc và bàn giao mà không nhân đôi phần còn lại

### 5.1. Các bước nghiệp vụ cơ bản

1. Người có quyền duyệt chốt phạm vi, đơn vị tính và điều kiện xác nhận.
2. Điều phối chọn các đơn vị còn mở, chưa được giữ chỗ và không bị khóa; giao cho một bộ phận.
3. Bộ phận nhận xác nhận trách nhiệm. Theo quy ước của bài, giữ chỗ có hiệu lực tại thời điểm việc giao được chấp nhận. Khi đề nghị còn chờ, quyền xử lý chưa được chuyển.
4. Sau khi thực hiện phần việc hành chính, người có quyền xác nhận gửi mã các đơn vị đã hoàn thành cùng bằng chứng bàn giao.
5. Hệ thống kiểm tra quyền, phạm vi, trùng lặp và hiệu lực giữ chỗ. Chỉ sau khi chấp nhận mới chuyển các đơn vị tương ứng từ `H` sang `E`.
6. Điều phối tiếp tục giao phần còn lại hoặc đề nghị rút đúng thẩm quyền; tài chính ghi nhận theo xác nhận còn hiệu lực và chính sách giá giả lập.

```mermaid
flowchart TD
    A["Phạm vi được duyệt"] --> B["Phần chưa giữ chỗ U"]
    B -->|Giao và được nhận| C["Phần đang giữ chỗ H"]
    C -->|Xác nhận hợp lệ có bằng chứng| D["Đã thực hiện E"]
    C -->|Trả giữ chỗ, chưa rút nhu cầu| B
    B -->|Duyệt rút| F["Đã rút W"]
    C -->|Giải phóng giữ chỗ và duyệt rút| F
    C -->|Bàn giao được nhận| G["Giữ chỗ chuyển sang chủ mới"]
    G --> C
    D -->|Sửa sai đã được duyệt, chứng minh chưa làm| B
```

Mũi tên sửa sai không phải nút “hoàn tác công việc thực tế”. Nó chỉ phản ánh trường hợp đã xác định bản ghi hoàn thành bị ghi sai và đơn vị đó thực tế chưa làm. Nếu đã làm thật nhưng miễn phí, sửa phân bổ người trả hoặc sửa phiên bản đầu ra, `E` không giảm chỉ vì tiền hoặc tài liệu thay đổi.

### 5.2. Chuyển trách nhiệm khác với chuyển kết quả

Bàn giao có thể là chuyển **phần chưa làm** cho bộ phận khác hoặc chuyển **đầu ra đã làm** cho nơi tiếp nhận. Hai hành vi có tác động khác nhau:

- Chuyển phần chưa làm: thay chủ giữ chỗ của đúng các đơn vị; `E`, `W`, `R` không đổi.
- Chuyển đầu ra đã làm: tạo hoặc cập nhật biên bản giao nhận và quyền xem; không phát sinh thêm đơn vị hoàn thành.
- Trả giữ chỗ: `H` giảm, `U` tăng; nhu cầu còn đó nên `R` không đổi.
- Rút nhu cầu: `W` tăng, `R` giảm, phải có người có quyền chấp thuận và lý do.

Bàn giao phải ghi được phần nguồn, số lượng hoặc danh sách mã, bên gửi, bên nhận, thời điểm hiệu lực, phần tồn sau bàn giao và bằng chứng nhận. Không bàn giao lại phần đã có xác nhận hợp lệ như một phần chưa làm.

Trong lúc đề nghị bàn giao còn chờ chấp thuận, quy ước của bài là chủ cũ vẫn giữ quyền duy nhất; chủ mới chưa được xác nhận thực hiện. Khi bên nhận chấp thuận, việc kết thúc quyền nguồn và bắt đầu quyền đích phải có cùng điểm hiệu lực. Nếu hai bên cùng muốn thao tác ở ranh giới này, chỉ một quyết định được ghi nhận trước; bên còn lại phải đọc lại số dư hiện hành, không được ghi đè theo ảnh chụp màn hình cũ.

Một giữ chỗ hết hạn chỉ làm thay đổi khả năng tiếp tục giữ trách nhiệm theo chính sách đã được duyệt; nó không chứng minh phần việc chưa hề được làm. Khi có báo cáo thực hiện đang chờ, cần khóa giao lại và làm rõ trước, thay vì tự động giải phóng rồi giao cho nơi khác.

## 6. Quy tắc ghi nhận thực hiện và chống cộng trùng

Mỗi xác nhận cần chỉ ra dòng yêu cầu, phần việc, đơn vị hoặc mã các đơn vị, bằng chứng, người xác nhận, bộ phận, thời điểm xảy ra và thời điểm hệ thống ghi nhận. Thời điểm xảy ra có thể sớm hơn thời điểm ghi nhận; hai giá trị không được âm thầm thay thế nhau.

Các điều kiện chấp nhận trong mô hình:

- Dòng thuộc đúng lượt và đúng phạm vi phiên bản áp dụng; đơn vị tính khớp.
- Người xác nhận có quyền tại bộ phận và đúng phần việc; không chỉ dựa vào việc họ biết mã dòng.
- Mỗi đơn vị còn thuộc phần giữ chỗ của bên xác nhận và chưa được xác nhận, rút hoặc khóa tranh chấp.
- Bằng chứng đáp ứng điều kiện xác nhận đã thống nhất; dữ liệu nháp không tự trở thành hoàn thành.
- Không vượt số dư; không có đơn vị âm hoặc lẻ trái với quy ước đếm nguyên.
- Việc ghi xác nhận và tiêu thụ giữ chỗ phải cùng thành công hoặc cùng không có tác dụng nghiệp vụ, tránh đã tăng `E` nhưng vẫn để người khác giữ cùng đơn vị.

### 6.1. Gửi lặp không phải làm thêm

| Tình huống | Kết quả cần có |
|---|---|
| Cùng mã yêu cầu xử lý, cùng nội dung được gửi lại vì mất phản hồi | Trả tham chiếu kết quả xử lý cũ; không tăng `E`, không phát sinh phí mới |
| Cùng mã yêu cầu xử lý nhưng nội dung khác | Báo xung đột, không dùng yêu cầu sau để sửa ngầm yêu cầu trước |
| Mã thông điệp mới nhưng vẫn xác nhận đúng các bộ đã được ghi nhận | Phát hiện trùng nghiệp vụ theo mã đơn vị và dòng; không cộng thêm |
| Xác nhận mới cho các bộ khác, nằm trong phần còn lại hợp lệ | Xử lý như phần thực hiện mới sau khi kiểm tra đầy đủ |
| Thông điệp cũ được gửi lại sau khi xác nhận gốc đã bị sửa sai | Hiện liên kết sự kiện gốc và tình trạng hiệu lực hiện tại; không kích hoạt lại phần bị vô hiệu |

Có thể cần lưu dấu nhiều lần nhận thông điệp trong audit, nhưng sổ khối lượng chỉ chịu tác động một lần. Không xóa mọi log gửi lại để làm cho dữ liệu có vẻ “sạch”.

### 6.2. Xác nhận muộn sau bàn giao hoặc rút

Không tự chấp nhận một sự kiện chỉ vì bên gửi khai thời điểm thực hiện nằm trước bàn giao. Nếu hệ thống đã chuyển quyền hoặc rút phần đó, đưa thông điệp muộn vào hàng chờ đối soát, khóa phần liên quan và kiểm tra bằng chứng, chủ trách nhiệm lịch sử, thứ tự sự kiện và khả năng đã được nơi khác ghi nhận. Kết luận cần do người có quyền phân xử, không dựa duy nhất vào đồng hồ máy gửi.

Nếu thực tế đã làm trước bàn giao, quyết định đối soát có thể cần sửa bàn giao, phạm vi rút và tài chính liên quan. Không được vừa giữ nguyên `W` vừa cộng cùng đơn vị vào `E`. Nếu đó chỉ là lệnh xác nhận mới do bên đã mất quyền gửi, từ chối và ghi lý do; không tự cấp lại quyền vì trước đây bên đó từng giữ phần việc.

## 7. Ghi sai, sửa sai và tách khỏi miễn phí

Đã có xác nhận là đã có lịch sử cần bảo toàn. Người dùng không được sửa tổng “đã làm” từ 7 xuống 6 mà không biết đơn vị nào, vì sao giảm và những chứng từ nào chịu ảnh hưởng.

Quy trình sửa một đơn vị ghi nhầm:

1. Mở yêu cầu sửa, tham chiếu xác nhận gốc và mã đơn vị; nêu lý do, bằng chứng và các đối tượng liên quan.
2. Khóa thay đổi xung đột đối với đơn vị đó. Trong lúc chưa có quyết định, đánh dấu đang tranh chấp; không giảm `E` trước rồi cho bộ phận khác làm lại.
3. Người được phân quyền độc lập xem xét theo mức ảnh hưởng. Khi liên quan khoản phí đã ghi, cần tài chính tham gia xác định chứng từ điều chỉnh.
4. Nếu xác định **chưa làm thật nhưng ghi nhầm là đã làm**, ghi sự kiện vô hiệu hóa phần xác nhận sai. Giữ bản gốc, liên kết quyết định và bản chiếu số dư mới.
5. Đưa đơn vị về `U` theo quy ước của bài. Không tự tái cấp giữ chỗ cũ vì điều kiện nhận việc có thể đã thay đổi. Nếu cần làm tiếp, điều phối giao lại sau khi gỡ khóa.
6. Điều chỉnh phí và phần chia từng bên nếu chính sách tính theo đơn vị thực hiện; các khoản thu không bị xóa theo mà phải được đối soát riêng.

Nếu công việc thực tế đã hoàn thành nhưng đầu ra cần sửa nhãn hoặc bổ sung bản bàn giao, lưu phiên bản mới và liên kết bản trước; không tính một lần thực hiện thứ hai. Nếu công việc đã thực hiện hợp lệ nhưng được miễn tiền theo quyết định, giữ `E`, tạo điều chỉnh phí có lý do và thẩm quyền. “Không thu tiền” không đồng nghĩa “chưa làm”.

Nếu một đơn vị đã được số hóa nhưng sản phẩm bị tranh chấp chất lượng, cách xác định có đủ điều kiện xác nhận hay cần bổ sung bằng chứng phải được quy định riêng. Không coi việc sửa xác nhận là cách che giấu công việc đã xảy ra hoặc tự tạo quyền tính thêm tiền cho việc làm lại.

## 8. Phí giả lập: theo dõi nghĩa vụ khác với dòng tiền

### 8.1. Chính sách được giả định rõ ràng

Ca học tập áp dụng giá cố định **50.000 đồng/bộ chứng từ hành chính**; chỉ đơn vị có xác nhận thực hiện còn hiệu lực mới phát sinh phí. Không có phí hủy, thuế, giảm giá, trọn gói hoặc quy tắc làm tròn khác trong ca này. Đây là giả định đơn giản hóa, không phải bảng giá thật.

Phí của mỗi bộ được phân bổ: người sử dụng dịch vụ chịu 40%, một tổ chức bảo trợ giả lập chịu 60%. Tổ chức bảo trợ không được mặc định là doanh nghiệp bảo hiểm hoặc đại diện cho quyền lợi bảo hiểm có thật. Nếu vận dụng vào luồng viện phí/bảo hiểm, phải xác định quyền lợi, hạn mức và phản hồi chấp thuận thực tế trước khi phân bổ; không dùng tỷ lệ ví dụ thay cho hợp đồng.

```text
Phí thực hiện thuần = E × 50.000
Nghĩa vụ người sử dụng = Phí thực hiện thuần × 40%
Nghĩa vụ bảo trợ = Phí thực hiện thuần × 60%
Tổng nghĩa vụ hai bên = Phí thực hiện thuần
```

Không tính phí thực hiện cho `H`, `U` hoặc `W` theo chính sách giả lập này. Tiền thu trước được ghi là khoản đã nhận cần phân bổ, không phải bằng chứng hoàn thành. Bàn giao không tạo phí thứ hai. Đơn giá phải gắn phiên bản có hiệu lực; thay giá danh mục về sau không sửa ngầm giá của các xác nhận đã được ghi nhận.

### 8.2. Bốn sổ đối chiếu cần tách

| Sổ/chiều theo dõi | Nội dung |
|---|---|
| Khối lượng | Phạm vi duyệt, xác nhận có hiệu lực, rút, giữ chỗ, còn lại |
| Phí và điều chỉnh | Phí gốc, điều chỉnh tăng/giảm, phí thuần, xác nhận nguồn |
| Phân bổ nghĩa vụ | Số phải chịu của từng bên và phiên bản thỏa thuận |
| Thu, phân bổ thu, hoàn | Ai đã chuyển tiền, phân bổ vào nghĩa vụ nào, đã hoàn bao nhiêu, còn dư hoặc còn phải thu |

Một khoản thừa ở người sử dụng không tự bù cho khoản thiếu của bảo trợ. Thay người trả không thay `E`. Nếu phần mềm tính phí cập nhật chậm hơn hệ thống điều phối, màn hình phải chỉ rõ “chờ đồng bộ phí”; không hiển thị phí ước tính cũ như số đã đối soát xong.

Nếu sửa sai làm giảm phí đã lập chứng từ, giữ liên kết chứng từ gốc và chứng từ điều chỉnh. Hình thức chứng từ áp dụng phụ thuộc quy định và hệ thống triển khai; bài không hướng dẫn xử lý hóa đơn theo một pháp luật cụ thể.

## 9. Sản phẩm mẫu: 10 bộ được duyệt, 6 bộ hoàn thành hợp lệ

### 9.1. Dữ kiện và nhận diện phần việc

Dòng `DL-01` thuộc yêu cầu `YC-SH-51` được duyệt số hóa **10 bộ chứng từ hành chính**, mã `T01` đến `T10`. Có ba bộ phận giả lập A, B, C; họ chỉ được xem dữ liệu tối thiểu cần cho phần được phân công. Mỗi bộ chứng từ chỉ là đơn vị công việc, không phải một hồ sơ bệnh nhân hoặc một lượt tiếp nhận mới.

- A nhận giữ chỗ `T01–T06`.
- B nhận giữ chỗ `T07–T10`.
- Tại đầu ca, người sử dụng đã nộp trước 200.000 đồng, có biên nhận riêng.
- Giá và tỷ lệ chia phí áp dụng đúng mục 8.
- Xác nhận được chấp nhận khi có biên bản bàn giao số hóa hợp lệ của từng bộ và người xác nhận đúng quyền.

### 9.2. Diễn tiến khối lượng

Trong bảng, `P` luôn bằng 10; `H` chỉ tính một chủ giữ chỗ có hiệu lực cho mỗi bộ.

| Bước | Sự kiện đã được chấp nhận | `E` | `W` | `H` | `U` | `R` |
|---|---|---:|---:|---:|---:|---:|
| 0 | Duyệt phạm vi, chưa giao | 0 | 0 | 0 | 10 | 10 |
| 1 | A nhận 6 bộ, B nhận 4 bộ | 0 | 0 | 10 | 0 | 10 |
| 2 | A xác nhận `T01–T03` | 3 | 0 | 7 | 0 | 7 |
| 3 | B bàn giao `T09–T10` cho C, C đã nhận | 3 | 0 | 7 | 0 | 7 |
| 4 | C xác nhận `T09–T10` | 5 | 0 | 5 | 0 | 5 |
| 5 | Người có quyền duyệt rút `T04–T05`, chấm dứt giữ chỗ của A cho hai bộ đó | 5 | 2 | 3 | 0 | 3 |
| 6 | B xác nhận `T07–T08` theo sự kiện `XN-B-01` | 7 | 2 | 1 | 0 | 1 |
| 7 | Gửi lại nguyên `XN-B-01`, không có tác động mới | 7 | 2 | 1 | 0 | 1 |
| 8 | Duyệt sửa sai: chứng minh `T08` chưa làm; vô hiệu phần ghi sai, mở lại `T08` chưa giữ chỗ | 6 | 2 | 1 | 1 | 2 |
| 9 | Duyệt rút `T06` và `T08`; giải phóng giữ chỗ còn lại của A | 6 | 4 | 0 | 0 | 0 |

Tại bước 3, B chỉ còn giữ `T07–T08`; C giữ `T09–T10`; A vẫn giữ `T04–T06`. Tổng giữ chỗ vẫn là 7. Việc chuyển bộ phận không được biến tổng giữ chỗ thành 9 hoặc tăng số đã làm.

Tại bước 8, xác nhận gốc của B không bị xóa toàn bộ: `T07` vẫn hợp lệ, phần `T08` có quyết định vô hiệu riêng. Sáu bộ thực hiện hợp lệ cuối cùng là `T01`, `T02`, `T03`, `T07`, `T09`, `T10`. Bốn bộ đã rút là `T04`, `T05`, `T06`, `T08`. Sau quyết định sửa sai đã hoàn tất, `T08` được gỡ khóa đối soát nhưng chưa giữ chỗ; bước 9 rút nó theo quyết định mới, không tự gán lại cho B.

Kết quả cuối: `10 = 6 + 4 + 0 + 0`. Nhãn phù hợp là **đóng một phần, phần còn lại đã rút**, không phải “đã làm đủ 10 bộ”. Tỷ lệ thực hiện so với phạm vi ban đầu là 60%; tỷ lệ xử lý hết nghĩa vụ mở là 100%. Hai chỉ số đo hai điều khác nhau, phải ghi tên rõ ràng.

### 9.3. Đối soát phí theo từng mốc

| Mốc | `E` hiệu lực | Phí thuần | Người sử dụng 40% | Bảo trợ 60% |
|---|---:|---:|---:|---:|
| Sau bước 2 | 3 | 150.000 | 60.000 | 90.000 |
| Sau bước 4 | 5 | 250.000 | 100.000 | 150.000 |
| Sau bước 6 và gửi lặp bước 7 | 7 | 350.000 | 140.000 | 210.000 |
| Sau sửa sai bước 8 | 6 | 300.000 | 120.000 | 180.000 |
| Sau rút phần còn lại bước 9 | 6 | 300.000 | 120.000 | 180.000 |

Giả sử trước bước 8, hệ thống đã ghi tổng phí 350.000 đồng và tổ chức bảo trợ đã thanh toán 100.000 đồng. Điều chỉnh giảm do `T08` ghi sai là 50.000 đồng, gồm 20.000 đồng nghĩa vụ người sử dụng và 30.000 đồng nghĩa vụ bảo trợ. Tổng phí còn 300.000 đồng. Gửi lặp bước 7 không tạo khoản phí hoặc chứng từ tính thêm.

Sau bước 8, phần thừa của người sử dụng là `200.000 - 120.000 = 80.000` đồng, nhưng `R` vẫn là 2. Khi dòng còn mở, khoản này được theo dõi chờ phân bổ hoặc chờ quyết định hoàn, không tự hoàn ngay chỉ vì số dư hiện thời đang thừa. Sau bước 9, ca giả lập giả định người có quyền đã duyệt và thực hiện hoàn 80.000 đồng về đúng người nộp ban đầu, có chứng từ và tham chiếu khoản thu nguồn.

Đối chiếu cuối ca:

```text
Nghĩa vụ người sử dụng:              120.000
Đã thu người sử dụng:               200.000
Đã hoàn người sử dụng:               80.000
Thu ròng người sử dụng:             120.000

Nghĩa vụ bảo trợ:                   180.000
Đã nhận bảo trợ:                    100.000
Bảo trợ còn phải trả:                80.000

Tổng phí thuần:                     300.000
Tiền thu ròng: 200.000 + 100.000 - 80.000 = 220.000
Phải thu còn lại:                    80.000
Kiểm tra: 220.000 + 80.000 = 300.000
```

Dòng đã hết khối lượng còn lại nhưng chưa tất toán tài chính vì bảo trợ còn nợ 80.000 đồng. Màn hình cần thể hiện đồng thời hai kết luận này.

### 9.4. Các nhánh cần nêu trong yêu cầu nghiệm thu

- Nếu C chưa nhận bàn giao, B vẫn là chủ giữ chỗ của `T09–T10`; C không được xác nhận. Không tăng `E` chỉ vì có đề nghị chuyển.
- Nếu B cố xác nhận `T09` sau bàn giao, không chấp nhận như sự kiện mới. Nếu B báo đã thực hiện trước điểm bàn giao, đưa vào đối soát sự kiện muộn; khóa phần liên quan và không cộng chồng với C.
- Nếu A đề nghị rút `T03` ở bước 5, từ chối cách “rút phần chưa làm” vì `T03` đã được xác nhận. Phải phân loại đúng: sửa sai, thay đổi đầu ra hay miễn phí, với bằng chứng và quyền tương ứng.
- Nếu bản `XN-B-01` gửi lại có nội dung từ hai bộ thành ba bộ, báo xung đột cùng mã; không coi đó là cập nhật hợp lệ.
- Nếu yêu cầu rút `T06` và xác nhận thực hiện `T06` đến đồng thời, chỉ một chuyển dịch trên cùng số dư được chấp nhận. Yêu cầu còn lại phải đánh giá lại trạng thái mới; không thể vừa tính `E` vừa tính `W` cho `T06`.
- Nếu bước 8 mới có đề nghị chưa duyệt, chưa dùng ngay số 6 để tính phí cuối hoặc giao lại `T08`. Hiển thị đang tranh chấp và chờ quyết định.
- Nếu dịch vụ áp dụng giá trọn gói khác giả định, không lấy bảng tính tuyến tính trên làm đáp án thanh toán; phải mô hình hóa điều kiện phát sinh phí riêng.

### 9.5. Bộ tiêu chí nghiệm thu đầu-cuối

Sản phẩm đầu ra của ca là bộ quy tắc có thể dùng để nghiệm thu dòng `DL-01`: bảng diễn tiến mục 9.2, bảng đối soát mục 9.3 và các tiêu chí dưới đây. Mỗi tiêu chí kiểm tra cả số dư lẫn bằng chứng, không chỉ kiểm tra thông báo “thành công”.

| Mã | Given — trạng thái đầu vào | When — thao tác | Then — kết quả bắt buộc |
|---|---|---|---|
| AC-01 | Phạm vi v1 có đúng `T01–T10`, chưa giao | A nhận 6 bộ, B nhận 4 bộ | `P=10, E=0, W=0, H=10, U=0`; mỗi bộ có đúng một chủ giữ chỗ, có sự kiện nhận việc |
| AC-02 | A đã xác nhận `T01–T03`; B còn giữ `T07–T10` | C nhận bàn giao `T09–T10` | B chỉ còn giữ `T07–T08`; C giữ `T09–T10`; `E=3, H=7, R=7` không đổi, lưu điểm hiệu lực chuyển quyền |
| AC-03 | C đã xác nhận `T09–T10`, đã duyệt rút `T04–T05` | Chấp nhận `XN-B-01` cho `T07–T08`, rồi nhận lại nguyên thông điệp | Chỉ lần đầu tăng `E` lên 7 và phí lên 350.000; lần lặp trả kết quả cũ, có audit tiếp nhận nhưng không thêm khối lượng hay phí |
| AC-04 | `T07–T08` cùng thuộc xác nhận gốc; chứng cứ cho thấy `T08` chưa làm | Người có quyền duyệt sửa riêng `T08` | `E=6, W=2, H=1, U=1, R=2`; giữ hiệu lực `T07`, liên kết quyết định vô hiệu `T08`; phí giảm 50.000 với phân bổ giảm 20.000/30.000 |
| AC-05 | Đã gỡ khóa sau sửa sai, `T06` thuộc A và `T08` chưa giữ chỗ | Duyệt rút `T06` và `T08` | `E=6, W=4, H=0, U=0, R=0`; đóng một phần, không ghi đã thực hiện đủ 10; lịch sử giữ chỗ A kết thúc đúng quyết định |
| AC-06 | Ca đã đóng nghiệp vụ, người sử dụng nộp 200.000, bảo trợ trả 100.000 | Hoàn 80.000 đã được duyệt cho người nộp nguồn và ghi nhận thành công | Nghĩa vụ 120.000/180.000; thu ròng 220.000, phải thu bảo trợ 80.000; liên kết chứng từ thu/hoàn; tài chính vẫn chưa tất toán |
| AC-07 | C đã nhận bàn giao, B không còn quyền với `T09` | B gửi xác nhận mới hoặc báo một sự kiện thực hiện cũ | Xác nhận mới bị từ chối; báo thực hiện cũ được đưa đối soát và khóa phần liên quan; cả hai nhánh không tự cộng `E`, phát sinh phí hoặc cấp lại quyền cho B |

**Bốn điểm phân tích thiết kế:**

1. **Mã từng bộ thay cho chỉ lưu tổng:** Có thể vô hiệu riêng `T08` mà vẫn giữ `T07`; cũng phát hiện được gửi lại dưới mã thông điệp mới. Chỉ lưu số 7 rồi sửa thành 6 sẽ không chứng minh được đơn vị và khoản phí chịu ảnh hưởng.
2. **Giữ phạm vi ban đầu, ghi rút riêng:** `P=10` vẫn đối chiếu được 6 bộ hợp lệ và 4 bộ rút; không làm tỷ lệ thực hiện 60% thành 100% bằng cách giảm ngầm mẫu số. Phiên bản phạm vi chỉ thay khi có quyết định tương ứng.
3. **Một điểm hiệu lực bàn giao:** Quyền giữ chỗ nguồn kết thúc cùng lúc quyền đích bắt đầu, nên không có hai bên cùng xác nhận `T09`. Thông điệp muộn phải qua đối soát vì thời điểm do bên gửi khai không tự chứng minh quyền lịch sử.
4. **Tách khối lượng khỏi tiền và dấu vết:** Sửa sai `T08` tác động xác nhận, phí và phân bổ, nhưng không xóa khoản thu. Việc hoàn phải có quyết định và chứng từ riêng; audit ghi được lần lặp/từ chối mà không làm tăng khối lượng.

## 10. Quyền thao tác, giới hạn dữ liệu và audit

### 10.1. Ma trận quyền tối thiểu đề xuất

| Vai trò | Được làm | Không mặc định được làm |
|---|---|---|
| Tiếp nhận | Xem tổng tiến độ cần thiết cho lượt; ghi nhận đề nghị của người sử dụng | Duyệt tăng phạm vi, tự xác nhận thay bộ phận thực hiện |
| Điều phối | Giao, đề nghị bàn giao, trả giữ chỗ và theo dõi phần còn lại trong phạm vi được giao | Sửa xác nhận gốc, sửa nghĩa vụ từng bên để làm khớp số dư |
| Bộ phận thực hiện | Nhận phần việc, xác nhận phần thuộc quyền với bằng chứng | Xác nhận phần của bộ phận khác hoặc phần đã rút |
| Người duyệt nghiệp vụ | Duyệt rút, phê duyệt thay đổi phạm vi và quyết định sửa sai theo phân quyền | Tự sửa chứng từ thu/hoàn nếu không có quyền tài chính |
| Tài chính | Ghi phí, phân bổ nghĩa vụ, điều chỉnh và thu/hoàn theo quyết định | Tạo xác nhận thực hiện chỉ để hợp thức hóa khoản đã thu |
| Kiểm soát, kiểm toán | Đọc báo cáo và lịch sử theo mục đích được cấp phép | Sửa lịch sử nguồn hoặc xem toàn bộ nội dung hồ sơ ngoài nhu cầu |

Trong thiết kế có rủi ro cao, người tạo đề nghị sửa sai hoặc hoàn tiền không đồng thời là người duyệt cuối. Cơ chế cụ thể phải được tổ chức xác lập; bài không khẳng định một mô hình nhân sự áp dụng cho mọi cơ sở.

Dữ liệu bàn giao chỉ gồm mã phần việc, mục đích, trạng thái, khối lượng và quyền truy cập đầu ra cần thiết. Không đưa nội dung riêng tư không liên quan vào tên tác vụ hoặc log. Chuyển trách nhiệm xử lý không tự động cấp toàn bộ quyền xem hồ sơ; thu hồi quyền tác nghiệp của bên gửi tại điểm hiệu lực và xét riêng quyền xem lịch sử cần lưu.

### 10.2. Ba loại dấu vết khác nhau

1. **Sổ sự kiện khối lượng:** cho phép dựng lại `P`, `E`, `W`, `H`, `U` tại từng mốc; ghi duyệt, nhận giao, bàn giao, xác nhận, rút và sửa sai.
2. **Nguồn gốc và phiên bản:** cho biết đầu ra hoặc xác nhận nào được tạo từ đâu, ai tạo/sửa, bản nào thay thế bản nào và quyết định nào làm thay đổi hiệu lực.
3. **Audit truy cập/thao tác:** ai xem hoặc thao tác đối tượng nào, vai trò và mục đích, thời điểm, hành động, kết quả cho phép/từ chối, tham chiếu yêu cầu xử lý.

Các trường đối chiếu nên có: mã sự kiện, mã yêu cầu xử lý chống lặp, mã dòng, mã các đơn vị, chủ giữ chỗ nguồn/đích nếu có, người thực hiện và người duyệt, thời điểm xảy ra/ghi nhận/hiệu lực, phiên bản trước/sau, lý do, bằng chứng, tham chiếu phí và chứng từ chịu ảnh hưởng. Audit không cần chép nguyên nội dung chứng từ riêng tư nếu mã tham chiếu và quyền truy xuất đã đủ.

Không thay sổ khối lượng bằng log truy cập: log cho biết một người đã bấm xác nhận, nhưng chưa đủ để chứng minh xác nhận ấy được chấp nhận và tác động số dư ra sao. Ngược lại, chỉ có tổng khối lượng hiện tại cũng không cho biết ai từng truy cập trái phép. Sự kiện bị từ chối hoặc gửi lại vẫn có thể được audit mà không làm thay đổi khối lượng.

## 11. Thông tin nên hiển thị trên màn hình điều phối

Mỗi dòng nên có ít nhất: đơn vị tính; phiên bản phạm vi; `P`, `E`, `W`, `R`; tách `H` theo bộ phận và `U`; cờ khóa/đối soát; lần cập nhật cuối; đầu ra và xác nhận liên quan; cảnh báo chờ đồng bộ phí. Người dùng phải mở được chi tiết để biết bộ nào đã được tính, thay vì chỉ thấy một phần trăm tiến độ.

Trên ví dụ sau bước 8, nội dung dễ hiểu là:

```text
DL-01 • Số hóa bộ chứng từ hành chính
Được duyệt: 10 bộ | Đã xác nhận: 6 bộ | Đã rút: 2 bộ
Còn lại: 2 bộ = A đang giữ 1 bộ (T06) + chưa giữ 1 bộ (T08)
Sửa sai T08: đã duyệt, chưa giao lại
Phí thuần hiện hành: 300.000 đồng
Nghĩa vụ: người sử dụng 120.000; bảo trợ 180.000
```

Không ghi “chỉ còn 1” vì chỉ nhìn `U` hoặc chỉ nhìn giữ chỗ của A. Khi bộ phận A xem phần riêng, cần ghi rõ “còn tại A: 1 bộ” và không trình bày đó là phần còn lại toàn dòng.

Báo cáo tồn cần có tuổi chờ, bộ phận giữ, lý do khóa, thời hạn phản hồi và người xử lý tiếp theo. Báo cáo thực hiện cần tách khối lượng ban đầu, khối lượng đã rút, khối lượng hiệu lực và phần sửa sai. Tỷ lệ hoàn thành không được đẹp lên chỉ bằng việc làm biến mất phạm vi cũ khỏi mẫu số mà không giải thích.

## Lỗi thường gặp và cách sửa

| Lỗi | Hậu quả | Cách khắc phục |
|---|---|---|
| Dùng một trạng thái “đã xong” cho yêu cầu có nhiều phần | Che phần còn lại hoặc đóng sớm | Sổ khối lượng từng dòng; nhãn suy ra từ số dư và chốt kiểm soát |
| Trừ giữ chỗ khỏi tổng còn lại | Báo thiếu nghĩa vụ đang mở | `R = H + U`; nếu cần, đặt tên riêng cho phần có thể giao ngay |
| Chuyển bộ phận bằng cách sao chép dòng yêu cầu | Tăng giả phạm vi, xác nhận hoặc tiền | Bàn giao phần việc có mã nguồn và đích, không tạo nhu cầu mới |
| Cho cả hai bên giữ cùng một bộ trong lúc chờ nhận | Làm trùng và tranh chấp trách nhiệm | Quy định một chủ có hiệu lực, điểm chuyển quyền rõ ràng |
| Chống lặp chỉ bằng mã thông điệp | Mã mới vẫn cộng lại cùng bộ | Kết hợp dấu yêu cầu xử lý và định danh đơn vị nghiệp vụ |
| Sửa trực tiếp số “đã làm” | Mất bằng chứng, phí không còn truy được | Sự kiện sửa có phê duyệt, liên kết xác nhận gốc và điều chỉnh liên quan |
| Rút cả dòng đã có phần hoàn thành rồi xóa phí | Đánh mất sự thật thực hiện | Rút đúng phần chưa làm; giữ phần hợp lệ và xử lý tài chính riêng |
| Tự động trả tiền ngay khi số dư tạm thời thừa | Hoàn nhầm khi nghĩa vụ còn mở | Theo dõi khoản chưa phân bổ; hoàn theo quyết định và xác minh người nhận |
| Xem `R = 0` là không còn nợ | Bỏ sót phải thu hoặc hoàn chưa xong | Hai chiều trạng thái: hết việc và đối soát tài chính |
| Ghi mọi nội dung chứng từ vào audit | Mở rộng lộ dữ liệu không cần thiết | Lưu mã tham chiếu và thông tin tối thiểu, kiểm soát quyền xem chi tiết |

## 12. Câu hỏi dùng khi làm rõ yêu cầu với các bên

- Đơn vị đếm là gì? Có nhận diện riêng từng đơn vị không? Điều kiện nào mới cho phép xác nhận?
- Khi nói “còn lại”, người dùng đang nói toàn dòng, phần ở bộ phận mình hay phần chưa được giữ chỗ?
- Điểm chuyển trách nhiệm của bàn giao là lúc gửi, lúc nhận hay lúc được duyệt? Trong thời gian chờ ai giữ quyền?
- Khi có bằng chứng thực hiện đến muộn, ai được quyết định thứ tự hiệu lực và ai khóa việc giao lại?
- Những trường hợp nào là rút nhu cầu, ghi sai, sửa đầu ra, làm lại hoặc miễn phí? Mỗi loại làm thay đổi đại lượng nào?
- Giá có theo từng đơn vị thực hiện không? Ai chịu phí, phí hủy nếu có, và khoản đã thu được phân bổ/hoàn theo quyết định nào?
- Khi đóng nghiệp vụ, còn khoản nợ, khoản thừa, bản tin đang chờ hoặc tranh chấp nào phải hiện riêng?
- Người nào được xem tiến độ, bằng chứng, số tiền và audit? Bàn giao có thực sự cần mở thêm quyền xem nội dung hồ sơ không?

Các câu trả lời phải được thống nhất thành quy tắc trước khi triển khai. Không để đội phát triển tự suy ra chính sách rút, quyền sửa hoặc cách hoàn tiền chỉ từ tên nút trên giao diện.

## Bài thực hành

Các bài dưới đây là **năm ca hành chính độc lập**, không cộng khối lượng hoặc tiền với ca `DL-01` và không dùng dữ liệu thật. Chỉ áp dụng chính sách phí khi đề bài ghi rõ.

### Bài 1. Tính phần còn lại và trả giữ chỗ

Dòng `BT-A` số hóa 12 bộ, có `E=4`, `W=2`, `H=4`, `U=2`; bốn nhóm có danh sách mã không giao nhau. Bộ phận A trả giữ chỗ hai bộ trong nhóm `H`, chưa có xác nhận hay báo cáo thực hiện đối với hai bộ này và nhu cầu không bị rút.

**Đầu ra:** Lập bảng `P/E/W/H/U/R` trước và sau; kiểm tra hai đẳng thức bảo toàn. Giải thích vì sao công thức màn hình `R = P - E - W - H` sai khi nhãn cột là “Tổng còn lại”.

### Bài 2. Bàn giao đang chờ và đã nhận

Dòng `BT-B` có 8 bộ `B01–B08`, tất cả do A giữ, chưa làm, chưa rút. A đề nghị chuyển `B07–B08` cho C. Trước khi C nhận, nhân viên C có quyền xác nhận tại C gửi xác nhận mới cho `B07`. Sau đó C nhận bàn giao hợp lệ rồi xác nhận `B07` với đủ bằng chứng. Cuối cùng A gửi báo cáo rằng `B08` đã được làm trước bàn giao, kèm thời điểm tự khai; chưa có quyết định đối soát.

**Đầu ra:** Lập bảng ba mốc: còn chờ nhận, sau nhận, sau xác nhận hợp lệ. Ghi `E/H/U/R`, chủ từng nhóm và quyết định cho yêu cầu đầu tiên của C. Nêu cách xử lý báo cáo muộn của A sao cho không đếm trùng hoặc giao lại `B08` khi đang tranh chấp.

### Bài 3. Gửi lặp, xung đột và sửa riêng một bộ

Dòng `BT-C` có `P=6`, `E=2` gồm `C01–C02`; A giữ `C03–C06`, không có phần rút hay chưa giữ chỗ. Xử lý lần lượt:

1. `K-C-01` xác nhận `C03–C04`, đúng quyền và đủ bằng chứng.
2. Gửi lại nguyên `K-C-01` vì mất phản hồi.
3. Gửi cùng `K-C-01` nhưng thêm `C05` vào nội dung.
4. Gửi mã mới `K-C-02` chỉ cho `C04` đã được tính.
5. Có quyết định sửa sai hợp lệ chứng minh `C04` chưa làm; vô hiệu riêng bộ này, đưa về chưa giữ chỗ và đã gỡ khóa, chưa giao lại.

**Đầu ra:** Lập bảng kết quả chấp nhận/từ chối/không tác động mới cho từng bước và `E/H/U/R` sau mỗi bước. Chỉ ra tối thiểu bốn liên kết cần lưu để bảo toàn hiệu lực `C03` và truy vết việc sửa `C04`. Không cần tính phí trong ca này.

### Bài 4. Đóng nghiệp vụ nhưng còn phải thu

Dòng `BT-D` được duyệt 7 bộ, cuối ca có 4 bộ xác nhận hợp lệ và 3 bộ được duyệt rút; không còn giữ chỗ, bản tin chờ hay tranh chấp. Chính sách giả lập riêng: 70.000 đồng/bộ hợp lệ, người sử dụng chịu 25%, tổ chức bảo trợ chịu 75%, không phí hủy/thuế/giảm giá. Người sử dụng đã nộp 120.000 đồng; bảo trợ đã trả 90.000 đồng. Sau khi chốt nghĩa vụ, người có quyền duyệt hoàn toàn bộ phần thừa của người sử dụng và việc hoàn đã thành công về đúng nguồn.

**Đầu ra:** Tính phí thuần, nghĩa vụ từng bên, tiền hoàn, thu ròng và phải thu từng bên. Viết hai dòng trạng thái hiển thị riêng cho nghiệp vụ và tài chính; kiểm tra thu ròng cộng phải thu bằng phí thuần.

### Bài 5. Thiết kế nghiệm thu cho một đơn vị bị khóa

Dòng `BT-E` có 5 bộ: `E01–E03` đã xác nhận, `E04` đã rút hợp lệ, `E05` chưa giữ chỗ nhưng bị khóa vì có báo cáo thực hiện đang tranh chấp. Chưa có kết luận sửa sai. Nhân viên tiếp nhận chỉ có quyền xem tiến độ và tạo đề nghị, không có quyền xem tệp chứng từ, duyệt sửa hoặc hoàn tiền. Nhân viên này muốn đóng dòng và mở tệp bằng mã đã biết; tài chính đề nghị ghi nguyên nội dung chứng từ vào audit để tra cứu dễ hơn.

**Đầu ra:** Viết bốn tiêu chí Given–When–Then kiểm tra đóng dòng, giao lại `E05`, mở tệp ngoài quyền và cách ghi audit tối thiểu. Phác thảo hai bản ghi audit cho một lần xem tiến độ được phép và một lần mở tệp bị từ chối, gồm vai trò/mục đích, đối tượng, thời điểm giả lập, hành động, kết quả và mã yêu cầu; không chép nội dung chứng từ. Nêu điều kiện để ca có thể được đóng nghiệp vụ về sau.

## Câu hỏi tự kiểm tra

1. Vì sao báo cáo phải phân biệt phạm vi ban đầu `P` với phạm vi còn nhu cầu `P-W`, thay vì đổi tên qua lại cho cùng một cột?
2. Trả giữ chỗ và rút nhu cầu khác nhau thế nào về nghĩa vụ tiếp tục thực hiện?
3. Nếu chỉ sửa nhãn của đầu ra hành chính đã bàn giao hợp lệ, vì sao không tăng hoặc giảm `E`?
4. Khi bảng giá danh mục thay đổi, có được tự tính lại các xác nhận cũ theo giá mới không? Cần biết thông tin gì để quyết định?
5. Vì sao thời điểm thực hiện do bên gửi khai không đủ để tự chấp nhận một xác nhận đến sau khi chuyển quyền?
6. Giữ chỗ đã hết hạn nhưng có báo cáo thực hiện đang chờ, vì sao không được mặc định giao ngay phần việc ấy cho nơi khác?
7. Vì sao nhiều bản ghi audit cho cùng một lần xử lý không chứng minh đã thực hiện nhiều lần? Cần nhìn dấu vết nào để kiểm tra tác động khối lượng?

## Đáp án gợi ý

<details>
<summary>Đáp án 5 bài thực hành</summary>

### Bài 1

| Mốc | `P` | `E` | `W` | `H` | `U` | `R` |
|---|---:|---:|---:|---:|---:|---:|
| Trước trả giữ chỗ | 12 | 4 | 2 | 4 | 2 | 6 |
| Sau trả hai bộ | 12 | 4 | 2 | 2 | 4 | 6 |

Trước: `12=4+2+4+2`, `6=4+2`. Sau: `12=4+2+2+4`, `6=2+4`. Trả giữ chỗ chỉ chuyển `H` sang `U`, không giảm nghĩa vụ mở. Công thức sai cho ra 2 trước thao tác và 4 sau thao tác, đó là `U`, không phải tổng `R=6`; giữ chỗ vẫn là phần chưa làm.

### Bài 2

| Mốc | `E` | `H` | `U` | `R` | Chủ giữ chỗ |
|---|---:|---:|---:|---:|---|
| Đề nghị còn chờ nhận | 0 | 8 | 0 | 8 | A giữ `B01–B08`; C chưa có quyền tác nghiệp |
| C đã nhận hợp lệ | 0 | 8 | 0 | 8 | A giữ `B01–B06`; C giữ `B07–B08` |
| C xác nhận `B07` hợp lệ | 1 | 7 | 0 | 7 | A giữ 6 bộ; C giữ `B08`; `B07` thuộc `E` |

Lần đầu của C bị từ chối dù nhân viên có quyền xác nhận tại C, vì chưa có quyền trên phần việc đang thuộc A. Bàn giao được nhận chỉ đổi chủ, không đổi tổng `H` hoặc `E`. Báo cáo muộn của A về `B08` đi vào đối soát; khóa phần liên quan, giữ số dư hiện hành có cờ tranh chấp, chưa cộng `E` hoặc tự trả giữ chỗ. Người có quyền kiểm tra bằng chứng, chủ lịch sử và thứ tự hiệu lực trước khi kết luận; không chỉ tin thời điểm máy gửi.

### Bài 3

| Bước | Kết quả | `E` | `H` | `U` | `R` |
|---|---|---:|---:|---:|---:|
| 1 | Chấp nhận hai bộ mới | 4 | 2 | 0 | 2 |
| 2 | Trả kết quả cũ, không tác động mới | 4 | 2 | 0 | 2 |
| 3 | Từ chối xung đột cùng mã, không ghi nhận `C05` | 4 | 2 | 0 | 2 |
| 4 | Từ chối trùng nghiệp vụ `C04` dù mã mới | 4 | 2 | 0 | 2 |
| 5 | Chấp nhận quyết định sửa riêng `C04` | 3 | 2 | 1 | 3 |

Ở tất cả các bước `W=0`, `P=6`; cuối cùng `6=3+0+2+1`. `C03` vẫn hợp lệ, A vẫn giữ `C05–C06`; `C04` thuộc `U` và không tự quay lại quyền giữ chỗ của A. Các liên kết cần có: (a) mã xử lý và nội dung gốc `K-C-01`; (b) xác nhận gốc tới từng bộ và bằng chứng; (c) quyết định sửa tới riêng `C04`, người duyệt và lý do; (d) bản chiếu/phiên bản mới tới xác nhận cũ và sự kiện vô hiệu một phần. Audit bổ sung ghi lần lặp và hai lần từ chối, không thay thế sổ hiệu lực khối lượng.

### Bài 4

- `P=7, E=4, W=3, H=0, U=0, R=0`: hết nghĩa vụ mở, nhưng chỉ thực hiện 4 trong 7 bộ được duyệt.
- Phí thuần: `4 × 70.000 = 280.000` đồng.
- Người sử dụng chịu `280.000 × 25% = 70.000`; bảo trợ chịu 210.000 đồng.
- Hoàn người sử dụng: `120.000 - 70.000 = 50.000`; thu ròng bên này còn 70.000, không còn phải thu.
- Bảo trợ đã trả 90.000, còn phải trả `210.000 - 90.000 = 120.000` đồng; không lấy khoản thừa của người sử dụng tự bù vào đây.
- Tổng thu ròng: `120.000 + 90.000 - 50.000 = 160.000`; kiểm tra `160.000 + 120.000 = 280.000`.

Hiển thị “Nghiệp vụ: đóng một phần, 4 bộ thực hiện và 3 bộ đã rút” và “Tài chính: còn phải thu bảo trợ 120.000 đồng; hoàn người sử dụng 50.000 đồng đã xong”. Hai chiều độc lập vì không còn phần cần làm không xóa nghĩa vụ trả tiền của bảo trợ.

### Bài 5

| Tiêu chí | Given | When | Then |
|---|---|---|---|
| Đóng dòng | `P=5,E=3,W=1,H=0,U=1,R=1`, `E05` đang tranh chấp | Tiếp nhận đề nghị đóng | Không cho đóng nghiệp vụ; hiển thị `R=1` và lý do chờ đối soát, không đổi `U` thành 0 để làm khớp |
| Giao lại | `E05` thuộc `U` nhưng bị khóa | Điều phối đề nghị giao | Chặn giao lại đến khi có kết luận và được gỡ khóa, vì chưa giữ chỗ không đồng nghĩa chắc chắn chưa làm |
| Xem tệp | Tiếp nhận biết mã nhưng không có quyền đọc tệp | Gửi yêu cầu mở | Từ chối, ghi đối tượng và kết quả kiểm tra quyền; không tự cấp quyền hoặc đưa nội dung tệp vào thông báo lỗi |
| Audit tối thiểu | Có nhu cầu tra cứu sự kiện | Tài chính đề nghị chép toàn bộ chứng từ vào audit | Dùng mã tham chiếu và metadata cần thiết; quyền truy xuất nội dung kiểm tra riêng, không sao chép dữ liệu riêng tư chỉ để tra cứu thuận tiện |

Hai bản ghi audit giả lập tối thiểu, dùng cùng ngày minh họa cố định và không chứa dữ liệu cá nhân thật:

| Mã yêu cầu | Vai trò / mục đích | Đối tượng | Thời điểm ghi nhận giả lập | Hành động | Kết quả |
|---|---|---|---|---|---|
| `REQ-E-01` | Tiếp nhận / thông báo tiến độ trong lượt được giao | Bản tóm tắt tiến độ `BT-E` | `2030-01-02T09:00:00+07:00` | Xem tiến độ | Cho phép theo quyền tiến độ |
| `REQ-E-02` | Tiếp nhận / yêu cầu mở bằng chứng | Tệp tham chiếu `FILE-E05-v1` | `2030-01-02T09:01:00+07:00` | Đọc tệp | Từ chối: ngoài phạm vi quyền nội dung |

Triển khai thực tế còn phải nhận diện tài khoản tác nhân và liên kết sự kiện, nhưng không cần chép nội dung tệp vào audit. Sau này chỉ đóng khi có quyết định có thẩm quyền giải quyết `E05` vào đúng nhóm (xác nhận nếu đủ điều kiện hoặc rút nếu thực tế chưa làm và được duyệt), không còn tranh chấp/bản tin chờ, `R=0` và không còn giữ chỗ hoạt động. Giữ nguyên dấu vết cũ; kiểm tra tài chính riêng, không dùng quyết định đóng để tự xóa nợ hoặc tạo hoàn tiền.

</details>

<details>
<summary>Đáp án 7 câu hỏi tự kiểm tra</summary>

1. `P` bảo toàn phạm vi đã duyệt, còn `P-W` cho biết phần không bị rút ở thời điểm xem. Thay ý nghĩa một cột làm sai so sánh theo thời gian và che việc rút; vì vậy phải đặt tên và mẫu số tỷ lệ rõ ràng.
2. Trả giữ chỗ chuyển `H` sang `U`, nhu cầu vẫn mở nên `R` không đổi. Rút cần phê duyệt và chuyển phần chưa làm sang `W`, làm `R` giảm; không dùng trả giữ chỗ để tuyên bố hết nghĩa vụ.
3. Đơn vị công việc đã được xác nhận hợp lệ vẫn là cùng đơn vị đó. Sửa nhãn tạo phiên bản đầu ra có nguồn gốc, không tạo thêm công việc hoặc chứng minh công việc cũ chưa làm; vì thế `E` không đổi nếu hiệu lực xác nhận không thay đổi.
4. Không tự tính lại. Cần biết phiên bản giá, thời điểm hiệu lực, thỏa thuận áp dụng và quyết định điều chỉnh hợp lệ nếu có; thay danh mục hiện tại không phải quyền sửa ngầm phí lịch sử.
5. Thời điểm tự khai có thể sai hoặc thiếu ngữ cảnh quyền, còn bộ phận mới có thể đã xử lý. Cần kiểm tra bằng chứng, chủ trách nhiệm lịch sử và thứ tự hiệu lực; thông điệp muộn đi đối soát để tránh cùng một bộ vừa bị rút vừa được tính thực hiện hoặc bị tính hai lần.
6. Hết hạn quyền giữ chỗ không chứng minh chưa có công việc thực tế. Phải khóa giao lại phần có báo cáo đang chờ và xác minh trước, nếu không sẽ tạo xử lý trùng dù tổng `E` tạm thời chưa tăng.
7. Audit có thể ghi lần nhận lại, sự kiện bị từ chối hoặc các ứng dụng cùng quan sát một hành động. Tác động số dư phải đối chiếu với sổ sự kiện khối lượng đã chấp nhận theo mã đơn vị, mã xử lý và hiệu lực sửa sai; nguồn gốc bổ sung chuỗi phiên bản, không lấy số log làm số lần thực hiện.

</details>

## Checklist nghiệm thu

- [ ] Mỗi dòng có đơn vị đếm, phiên bản phạm vi và mã đơn vị để phát hiện phần giao nhau.
- [ ] Kiểm tra được `P=E+W+H+U` và `R=P-E-W=H+U` sau từng sự kiện chấp nhận, không có số âm.
- [ ] Tách hồ sơ, lịch, lượt, yêu cầu, phần việc, xác nhận, đầu ra và phí; không dùng một mã thay tất cả.
- [ ] Đề nghị bàn giao đang chờ không chuyển quyền; khi nhận, chủ nguồn/đích thay tại cùng điểm hiệu lực.
- [ ] Gửi lặp cùng mã và cùng nội dung trả kết quả cũ; cùng mã khác nội dung hoặc mã mới trùng đơn vị không tăng khối lượng/phí.
- [ ] Sửa riêng đơn vị sai giữ xác nhận gốc và phần còn đúng; chỉ áp dụng sau quyết định có thẩm quyền, liên kết phiên bản và điều chỉnh phí.
- [ ] Phân biệt trả giữ chỗ, rút nhu cầu, sửa sai, sửa đầu ra và miễn phí; mỗi loại có tác động đúng đại lượng.
- [ ] Đơn vị chưa giữ chỗ nhưng bị khóa không được giao lại; thông điệp muộn và thao tác đồng thời không làm một bộ thuộc hai nhóm.
- [ ] Phí, nghĩa vụ từng bên, phân bổ thu/hoàn và phải thu được đối chiếu riêng; ca mẫu giữ đúng `300.000 = 220.000 + 80.000`.
- [ ] Màn hình tách đóng nghiệp vụ với tất toán tài chính; không ghi “thực hiện đủ” khi phần còn lại được rút.
- [ ] Kiểm tra quyền trên cả vai trò và phần việc; bàn giao không tự cấp toàn bộ quyền hồ sơ, tệp hoặc tài chính.
- [ ] Sổ khối lượng, nguồn gốc và audit nối được bằng tham chiếu; có dấu vết cho lần từ chối/lặp nhưng không sao chép nội dung riêng tư thừa vào log.

## Kết luận

Quản lý thực hiện một phần không phải thêm nhãn “partial” vào dòng dịch vụ. Cần bảo toàn phạm vi được duyệt, đếm một lần phần thực hiện có hiệu lực, tách phần đã rút khỏi phần còn mở và giữ đúng một chủ trách nhiệm cho mỗi phần việc. Khi bàn giao, gửi lặp hoặc sửa sai, sổ khối lượng, nguồn gốc, quyền và tài chính phải truy vết được cùng một chuỗi sự kiện. Hết khối lượng còn lại chưa đồng nghĩa đã thực hiện đủ phạm vi ban đầu, và cũng chưa đồng nghĩa đã hết nghĩa vụ tài chính.

## Tài liệu tham khảo

- [HL7 FHIR R4 4.0.1: Task, Scope and Usage; Boundaries and Relationships](https://www.hl7.org/fhir/R4/task.html): tham khảo việc theo dõi trạng thái tác vụ và tách tác vụ khỏi đối tượng mà nó phục vụ. Trường `owner`, quan hệ `basedOn`/`partOf`, đầu vào và đầu ra gợi ý các câu hỏi cần mô hình hóa khi điều phối. Tài liệu không quy định các công thức khối lượng hoặc chính sách phí của ca này.
- [HL7 FHIR R4 4.0.1: Provenance](https://hl7.org/fhir/R4/provenance.html): tham khảo cách biểu diễn nguồn gốc của quá trình tạo hoặc sửa một phiên bản bản ghi, bao gồm chủ thể và thực thể liên quan. Từ đó bài đề xuất lưu liên kết bản gốc, quyết định sửa và phiên bản mới, không ghi đè làm mất lịch sử.
- [HL7 FHIR R4 4.0.1: AuditEvent](https://hl7.org/fhir/R4/auditevent.html): tham khảo mục đích audit bảo mật, kiểm soát truy cập và bảo vệ tính toàn vẹn nhật ký. Bài phân biệt audit với sổ khối lượng và nguồn gốc bản ghi; không xem một bản tin audit là căn cứ tự phát sinh phí.

Các nguồn trên đã được mở đối chiếu tại trang chính thức, dùng phiên bản R4 cố định để tránh trộn lẫn cấu trúc giữa các phiên bản. Mô hình `P/E/W/H/U`, nhãn tiếng Việt, cơ chế xác nhận và chính sách chia phí là thiết kế học tập của bài, không phải một hồ sơ tương thích FHIR đã hoàn chỉnh.
