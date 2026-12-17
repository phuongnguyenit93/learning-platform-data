# Xử lý thiếu tiền, thừa tiền và khoản nộp chưa rõ vận đơn

> **Trọng tâm bài học:** Phân loại thiếu tiền, thừa tiền và khoản nộp chưa rõ vận đơn theo từng lần giao, chứng cứ thu và từng lần chuyển trách nhiệm giữ tiền. **Nguyên tắc cốt lõi:** Chỉ phân bổ tiền đã được xác nhận vào nghĩa vụ có căn cứ; không sửa lịch sử hoặc bù trừ tùy tiện để làm hết chênh lệch.

## Mục tiêu học tập

- Phân biệt chênh lệch thu tại người nhận, chênh lệch nộp tiền và thiếu căn cứ phân bổ khoản nộp.
- Tính E, C, N và phần chưa phân bổ mà không nhân đôi COD theo số kiện hoặc lượt quét.
- Nối nhật ký quét mã, POD, bảng kê COD và chứng từ bàn giao để xác định đúng đoạn trách nhiệm cần xác minh.
- Thiết kế điều kiện phân bổ, duyệt xử lý và đóng hồ sơ khi có giao một phần, tiền thừa hoặc khoản nộp nhiều ứng viên.
- Kiểm chứng các quy tắc bằng tiêu chí nghiệm thu cho quét trùng, sai thứ tự, mất kết nối và nộp bổ sung sau chốt.

Trong đối soát COD, một số tiền đã vào tài khoản không có nghĩa là mọi vận đơn liên quan đã được thanh toán đúng. Ngược lại, một vận đơn chưa có khoản nộp được phân bổ cũng chưa đủ để kết luận nhân viên giao nhận làm mất tiền. Khoản nộp có thể đang chờ ngân hàng xác nhận, bị ghi nhầm tham chiếu, thuộc ca khác hoặc chưa tìm được chứng từ bàn giao.

Mục tiêu nghiệp vụ là giải thích được chuỗi **phải thu ở lần giao nào → đã thu từ người nhận bao nhiêu → ai đang giữ → đã bàn giao hoặc nộp bao nhiêu → đã gắn cho vận đơn nào → còn phải xử lý gì**. Mỗi chênh lệch cần có chứng cứ, người xử lý và dấu vết quyết định; không làm cho số liệu “khớp” bằng cách sửa số phải thu hoặc gán tiền tùy tiện.

Các mã và số tiền trong bài đều là dữ liệu giả lập để học tập, đơn vị VND. Quy tắc chấp nhận giao một phần, thời hạn nộp, hạn mức duyệt và thời điểm chốt phải lấy từ chính sách của doanh nghiệp được phân tích, không mặc định giống nhau giữa các đơn vị logistics.

## 1. Định vị chênh lệch trong luồng COD

### 1.1. Không dùng các đối tượng thay thế cho nhau

| Đối tượng | Vai trò khi tìm chênh lệch COD |
|---|---|
| Đơn hàng | Thể hiện giao dịch của người bán; có thể được tách thành nhiều lần xuất hoặc vận đơn. Tổng giá trị đơn không tự động là COD phải thu của từng vận đơn. |
| Kiện hàng | Đơn vị vật lý được quét và bàn giao. Hai kiện của cùng một vận đơn không nhất thiết có hai nghĩa vụ thu tiền riêng. |
| Vận đơn | Đối tượng theo dõi dịch vụ vận chuyển và liên kết nghĩa vụ COD theo quy tắc đã thống nhất. |
| Lần giao | Một lần thực hiện giao nhận cụ thể; có kết quả, thời điểm, người thực hiện và bằng chứng. Một vận đơn có thể có nhiều lần giao. |
| Phiếu bàn giao tiền | Chứng từ chuyển trách nhiệm giữ tiền giữa người giao nhận, thu ngân hoặc điểm khai thác. Đây không phải là một lần thu mới từ người nhận. |
| Khoản nộp | Một giao dịch tiền mặt được nhận tại quỹ hoặc một giao dịch ngân hàng; có thể bao phủ nhiều vận đơn. |
| Dòng phân bổ COD | Liên kết một phần của khoản nộp với nghĩa vụ COD cụ thể. Một khoản nộp có thể có nhiều dòng phân bổ và một nghĩa vụ có thể được bù đủ qua nhiều khoản nộp. |

Ví dụ, đơn hàng gồm hai kiện không cho phép hệ thống nhân đôi COD khi cả hai kiện đều được quét “đã giao”. Nếu giao một phần được phép, số phải thu phải gắn với phần hàng đã giao được xác nhận, không chỉ đếm số lượt quét.

### 1.2. Tách ba bài toán thường bị trộn lẫn

1. **Thu tại người nhận:** số thực thu có bằng số phải thu hợp lệ của phần đã giao không?
2. **Giữ và bàn giao tiền:** số người có trách nhiệm đã giao hoặc nộp có bằng số họ thực tế đã nhận giữ không?
3. **Phân bổ khoản nộp:** số tiền đã được xác nhận có được gắn đúng nghĩa vụ COD không?

Sau ba bước này mới xem phần tiền đủ điều kiện chuyển cho người bán. Việc đã chuyển người bán là một luồng tiếp theo, không được dùng để che phần thiếu hoặc phân bổ sai ở các bước trước.

Một nhân viên giao hàng đã có phiếu bàn giao 700.000 đồng được thu ngân xác nhận thì trách nhiệm giữ khoản tiền đó đã chuyển theo quy tắc bàn giao của doanh nghiệp. Nếu tiền vào ngân hàng sau đó chỉ có 650.000 đồng, cần kiểm tra đoạn **thu ngân → ngân hàng**, thay vì tự động quy thiếu 50.000 đồng cho nhân viên giao hàng.

## 2. Xác định số nào đang thiếu hoặc thừa

Chọn một phạm vi đối soát rõ ràng: đơn vị tiền tệ, người hoặc điểm đang giữ tiền, ca làm việc, kỳ chốt và danh sách nghĩa vụ COD. Không so một khoản nộp gộp cả ngày với bảng kê của riêng một ca mà không tách phạm vi.

Với một nghĩa vụ COD đã xác định được căn cứ:

- **E**: số phải thu hợp lệ từ người nhận, theo phần hàng được giao và phiên bản số tiền có hiệu lực tại lần giao.
- **C**: số thực thu có bằng chứng từ người nhận.
- **N**: số tiền đã nhận nộp được xác nhận và phân bổ hợp lệ cho nghĩa vụ đó.

Các chênh lệch có ý nghĩa khác nhau:

```text
Chênh lệch thu tại người nhận = C - E
Chênh lệch nộp so với thực thu = N - C
Khoảng còn thiếu so với phải thu = E - N
```

- `C < E`: có dấu hiệu thu thiếu tại lần giao; cần kiểm tra số phải thu có đúng phiên bản không và có căn cứ giảm COD hay không.
- `C > E`: có dấu hiệu thu thừa từ người nhận; phần thừa không tự trở thành tiền phải trả người bán.
- `N < C`: còn tiền thực thu chưa được nộp hoặc chưa được phân bổ, nhưng phải loại trừ các khoản đang luân chuyển và chứng từ chưa cập nhật trước khi kết luận thiếu tiền.
- `N > C`: có thể phân bổ quá mức, ghi trùng khoản nộp, hoặc có nguồn tiền khác bị gán vào nghĩa vụ. Không sửa C cho bằng N để xóa cảnh báo.

**Không biết C khác với C bằng 0.** Nếu thiết bị chưa đồng bộ chứng từ thu, phải để trạng thái “chưa xác minh thực thu”, không tạo một khoản thu bằng 0 rồi tính ra thiếu tiền. Tương tự, ảnh lệnh chuyển khoản chưa chứng minh tiền đã được ngân hàng ghi nhận.

### Khoản nộp có phần chưa phân bổ

Với một khoản nộp đã được xác nhận:

```text
Số tiền khoản nộp còn hiệu lực
    = Tổng các dòng phân bổ còn hiệu lực + Số tiền chưa phân bổ
```

“Còn hiệu lực” phải tính đến các giao dịch đảo hoặc điều chỉnh có căn cứ, không xóa giao dịch cũ. Tổng phân bổ không được vượt số tiền còn hiệu lực; phần chưa phân bổ không được âm.

Một khoản nộp 500.000 đồng chỉ có căn cứ gắn 480.000 đồng cho vận đơn thì còn 20.000 đồng chờ xác minh nguồn. Đây là **thừa so với bảng kê đang có**, chưa phải bằng chứng người nhận đã bị thu thừa 20.000 đồng.

### Những khoản không được tự ý bù trừ

Tiền hàng COD, phí vận chuyển, phí thu hộ, tiền ứng, hoàn tiền cho người nhận và khoản bồi thường cần có loại nghiệp vụ riêng. Nếu được phép khấu trừ phí, bảng đối soát vẫn phải nhìn thấy số gốc và dòng phí theo quy tắc được duyệt. Không ghi một khoản nộp thấp hơn rồi coi phần hụt là phí mà không có căn cứ. Không bù thiếu của người này bằng thừa của người khác hoặc bù giữa hai chủ hàng chỉ vì tổng tiền bằng nhau.

## 3. Chứng cứ cần nối thành một chuỗi

Để phân tích một ngoại lệ, BA cần xác định mỗi sự kiện đến từ đâu, liên quan đến đối tượng nào và chứng minh được điều gì.

| Nguồn | Thông tin cần đối chiếu | Giới hạn của chứng cứ |
|---|---|---|
| Nhật ký quét mã | Mã kiện, vận đơn, lần giao, mã sự kiện, người thao tác, thiết bị, thời điểm xảy ra và thời điểm nhận tại hệ thống | Quét giao thành công không tự chứng minh tiền đã được thu hoặc nộp. |
| Bằng chứng giao hàng (POD) | Hàng hoặc số lượng thực giao, người nhận, kết quả lần giao, số COD được xác nhận nếu có, tệp chứng cứ liên kết | POD thiếu phần xác nhận tiền không nên bị diễn giải thành biên nhận thu tiền. |
| Bảng kê COD | Danh sách nghĩa vụ, số phải thu, số đã thu khai báo, người và ca chịu trách nhiệm, phiên bản bảng kê | Một bảng kê mới không được xóa dấu vết của phiên bản đã ký bàn giao. |
| Phiếu bàn giao quỹ | Bên giao, bên nhận, số đếm thực tế, thời điểm xác nhận, dòng vận đơn hoặc bảng kê liên quan | Phiếu đang chờ bên nhận xác nhận chưa phải bàn giao hoàn tất. |
| Sao kê hoặc xác nhận quỹ | Mã giao dịch nguồn, số tiền, trạng thái ghi nhận, nội dung chuyển, ngày giá trị và người nộp nếu có | Nội dung chuyển do người nộp nhập có thể sai; số tiền trùng không đủ để định danh vận đơn. |
| Hồ sơ điều chỉnh | Giá trị trước và sau, lý do, chứng cứ nguồn, người lập và duyệt | Không hợp thức hóa việc giảm COD chỉ để khớp với tiền đã nhận. |

Không cần thu thập dư thừa dữ liệu cá nhân. Người xử lý chỉ cần quyền xem chứng từ thuộc vụ việc và thông tin cần để xác minh. Dữ liệu tài khoản, hình ảnh người nhận hoặc thông tin liên hệ không nên xuất tràn ra báo cáo chênh lệch dùng chung.

### Hai thời điểm phải được giữ riêng

- **Thời điểm phát sinh:** lúc giao hàng, thu tiền hoặc bàn giao thực tế.
- **Thời điểm ghi nhận:** lúc dữ liệu đến hệ thống, ngân hàng ghi sổ hoặc người có quyền xác nhận.

Một lần thu lúc cuối ca được đồng bộ sáng hôm sau có thể làm thay đổi kết quả kỳ chốt trước. Hệ thống phải đưa vào danh sách cập nhật muộn hoặc mở yêu cầu điều chỉnh kỳ chốt theo chính sách, không âm thầm sửa báo cáo đã duyệt. Cần giữ cùng một mốc múi giờ khi so sánh ca giao nhận và ngày ngân hàng.

## 4. Luồng tiếp nhận và phân loại ngoại lệ

Sơ đồ dưới đây tách xác nhận tiền, xác minh căn cứ và đóng hồ sơ. Nhánh chờ chứng từ không đồng nghĩa tiền bị mất; nhánh phát hiện trùng không được tạo thêm tiền khả dụng.

```mermaid
flowchart TD
    A["Nhận khoản nộp và chứng từ nguồn"] --> B{"Tiền đã xác nhận và không trùng?"}
    B -->|Chưa xác nhận hoặc nghi trùng| C["Tạm giữ xử lý, không tăng tiền khả dụng"]
    C --> D["Xác minh quỹ, ngân hàng và mã giao dịch"]
    D --> B
    B -->|Có| E["Đối chiếu POD, lần giao và bảng kê COD"]
    E --> F{"Có phần đủ căn cứ liên kết duy nhất?"}
    F -->|Chưa có phần hợp lệ| G["Giữ khoản nộp chưa phân bổ"]
    G --> H["Bổ sung chứng từ, giữ lịch sử xác minh"]
    H --> E
    F -->|Có| I["Phân bổ trong giới hạn, giữ phần chưa rõ chưa phân bổ"]
    I --> J{"Còn chênh lệch hoặc tiền chưa rõ?"}
    J -->|Có| K["Mở hồ sơ đúng loại, đề xuất và duyệt xử lý"]
    K --> L["Xác nhận kết quả thu bổ sung, hoàn hoặc điều chỉnh"]
    J -->|Không| M["Kiểm tra số dư, chứng cứ và thẩm quyền đóng"]
    L --> M
```

### Bước 1: Ghi nhận nguyên trạng

Tiếp nhận khoản nộp và chứng từ nguồn với mã tham chiếu duy nhất. Giữ nguyên số tiền, thời điểm, nội dung chuyển và nguồn nhập. Nếu nhập tay thì lưu người nhập, lý do và ảnh hoặc mã chứng từ. Chưa đủ điều kiện xác nhận tiền thì để “chờ xác nhận”, không tạo phân bổ tài chính chính thức.

### Bước 2: Kiểm tra trùng và trạng thái giao dịch

Kiểm tra mã giao dịch từ nguồn, tài khoản hoặc điểm quỹ nhận và đơn vị tiền tệ. Cùng một giao dịch được nhập từ sao kê rồi lại nhập tay phải được phát hiện là ứng viên trùng, không tạo thêm tiền khả dụng. Hai giao dịch có cùng số tiền và nội dung nhưng mã nguồn khác nhau vẫn có thể là hai khoản thật; không tự xóa một khoản chỉ vì giống nhau.

### Bước 3: Xác định phạm vi và căn cứ phải thu

Tìm ca, người nộp, bảng kê, điểm giữ tiền và vận đơn có thể liên quan. Đối chiếu POD, các lần giao và phiên bản COD có hiệu lực. Với giao một phần, xác định chính xác phần đã giao có được phép thu riêng không. Nếu chưa xác định được E hoặc C thì phân loại “thiếu căn cứ đối soát”, chưa kết luận thu thiếu hay giữ thiếu.

### Bước 4: Phân bổ phần đủ chứng cứ

Nếu khoản nộp gộp có bảng kê được xác nhận, phân bổ theo các dòng đã chứng minh. Nếu chỉ chứng minh được một phần, chỉ phân bổ phần đó và giữ phần còn lại ở trạng thái chưa phân bổ. Lưu dấu vết khoản nộp và chứng cứ trên từng dòng, không chỉ một ghi chú chung ở đầu bảng kê.

### Bước 5: Mở hồ sơ chênh lệch đúng loại

Các loại nên tách biệt:

- Thiếu khi thu từ người nhận.
- Thiếu ở một lần bàn giao hoặc nộp tiền đã đến hạn.
- Thừa so với số thực thu hoặc bảng kê.
- Khoản nộp chưa rõ vận đơn.
- Dữ liệu đến muộn, chưa đến hạn hoặc giao dịch chưa xác nhận.
- Ghi trùng, phân bổ sai, giao dịch đảo hoặc số phải thu chưa đủ căn cứ.

Một hồ sơ có thể đổi loại khi có chứng cứ mới, nhưng lịch sử phân loại ban đầu và lý do đổi phải được giữ lại. “Đang xác minh” là trạng thái xử lý, không thay thế loại nguyên nhân.

### Bước 6: Xác minh và đề xuất cách xử lý

Giao hồ sơ cho bộ phận có thể bổ sung chứng cứ: vận hành giao nhận xác nhận lần giao, thu ngân xác nhận kiểm đếm, đối soát xác nhận phân bổ, tài chính xác nhận giao dịch tiền. Yêu cầu bổ sung phải nêu rõ mã hồ sơ, khoản tiền và chứng từ còn thiếu, không chỉ gửi yêu cầu “kiểm tra lại”.

### Bước 7: Duyệt và ghi nhận hành động

Các hành động như thu bổ sung, điều chỉnh nghĩa vụ COD, đảo phân bổ, hoàn tiền hoặc xử lý khoản thiếu cần quyền và bước duyệt phù hợp với chính sách. Người đề xuất không nên đồng thời tự duyệt hành động làm giảm số tiền còn phải xử lý. Ghi nhận giao dịch bổ sung hoặc đảo có liên kết nguồn, không sửa trực tiếp lịch sử thu hoặc nộp.

### Bước 8: Đóng có điều kiện

Đóng khi chứng từ và hành động xử lý đã hoàn tất, số dư hồ sơ đã được giải thích và người có thẩm quyền xác nhận. Việc “đã nhắc nộp bổ sung” hoặc “đã lập lệnh hoàn” chưa đủ: phải kiểm tra kết quả nhận tiền, hoàn tiền hoặc điều chỉnh được chấp thuận. Nếu chính sách cho phép đóng bằng một quyết định xử lý tổn thất, phải thể hiện riêng loại kết thúc này, không ghi là “đã thu đủ”.

## 5. Xử lý thiếu tiền: tìm đúng đoạn bị lệch

### 5.1. Thiếu tại lần giao

Giả sử số phải thu được xác nhận là 700.000 đồng nhưng biên nhận thực thu là 650.000 đồng. Chênh lệch thu tại người nhận là âm 50.000 đồng. Trước khi đề xuất thu bổ sung, cần trả lời:

- Có thay đổi hợp lệ về phần hàng giao hoặc số COD không? Ai phê duyệt và có hiệu lực trước hay sau lần giao?
- Biên nhận 650.000 đồng là số thực thu hay chỉ là dữ liệu gõ nhầm?
- Người nhận có thanh toán phần còn lại qua một kênh khác đã được xác nhận không?
- Có khoản thu nào bị gắn vào lần giao khác của cùng vận đơn không?

Nếu thực thu thật sự thiếu, ghi rõ khoản thiếu và cách xử lý được duyệt. Không tự tăng biên nhận lên 700.000 đồng, tự thu thêm ngoài quy trình hoặc tự đổi POD thành “giao thất bại” để làm biến mất nghĩa vụ tiền.

### 5.2. Thiếu ở bước nộp hoặc bàn giao

Nếu E = C = 700.000 đồng nhưng khoản nộp hợp lệ mới có 650.000 đồng, còn 50.000 đồng chưa được giải thích. Cần kiểm tra:

1. Có khoản nộp khác chưa phân bổ, nộp sau thời điểm cắt dữ liệu hoặc đang chờ xác nhận không?
2. Có phiếu bàn giao chuyển người giữ tiền không? Bên nhận đã xác nhận số đếm nào?
3. Khoản nộp bị trừ phí hay trả lại một phần có giao dịch, chứng từ riêng không?
4. Có phân bổ nhầm sang vận đơn khác, trùng bảng kê hoặc giao dịch đảo không?

Chỉ sau khi tách được các khả năng trên mới xác nhận khoản thiếu thuộc đoạn trách nhiệm nào. Khi thu bổ sung 50.000 đồng, phải tạo khoản nộp mới và phân bổ vào phần còn thiếu của nghĩa vụ ban đầu. Không đổi khoản nộp 650.000 đồng thành 700.000 đồng.

### 5.3. Chưa đến hạn không đồng nghĩa với thiếu

Một khoản thực thu đang trong ca chưa kết thúc hoặc đã bàn giao nhưng ngân hàng chưa ghi nhận theo thời hạn thông thường cần có nhãn “đang luân chuyển”. BA phải mô tả rõ điểm bắt đầu tính hạn, lịch làm việc áp dụng, mốc cảnh báo và mốc xác định quá hạn. Hạn nộp là quy tắc nội bộ được xác nhận; không suy từ thời điểm hệ thống nhận được lượt quét cuối.

## 6. Xử lý thừa tiền: tách phần rõ nguồn và phần chưa rõ

### 6.1. Thu thừa từ người nhận

Nếu E = 480.000 đồng và chứng cứ cho thấy C = 500.000 đồng, 20.000 đồng là khoản thu thừa cần xử lý theo quy trình được duyệt. Cần xác định đối tượng nhận lại tiền, kênh hoàn, người duyệt và bằng chứng hoàn thành. Phần 20.000 đồng không được chuyển cho người bán như COD hợp lệ chỉ vì nhân viên đã nộp toàn bộ 500.000 đồng.

Nếu số phải thu ban đầu sai, chỉ điều chỉnh E khi có căn cứ nghiệp vụ và phiên bản thay đổi được duyệt. Không lựa chọn giữa “tăng E” và “hoàn tiền” theo cách nào dễ làm bảng kê cân hơn.

### 6.2. Nộp thừa so với bảng kê

Giả sử E = C = 480.000 đồng, nhưng thu ngân xác nhận đã nhận 500.000 đồng từ người nộp. Có thể 20.000 đồng thuộc vận đơn khác, tiền ứng chưa hạch toán, số kiểm đếm sai ở chứng từ khác hoặc một khoản nộp trùng. Chưa có bằng chứng thì:

- Phân bổ tối đa 480.000 đồng vào nghĩa vụ đã xác minh.
- Giữ 20.000 đồng là phần chưa phân bổ, gắn với khoản nộp gốc và người đang xác minh.
- Không tự hoàn 20.000 đồng cho người nộp; người nộp chưa chắc là chủ thể có quyền nhận lại.
- Không dùng 20.000 đồng để bù khoản thiếu của ca khác nếu chưa có mối liên hệ và phê duyệt.

Nếu sau đó chứng minh 20.000 đồng thuộc một vận đơn khác, phân bổ phần còn lại theo căn cứ mới. Nếu chứng minh đã phân bổ sai, tạo thao tác đảo và phân bổ lại. Nếu phải hoàn, chỉ xác nhận hoàn tất sau khi kết quả chi trả được kiểm tra.

### 6.3. Không che sai lệch bằng tổng ròng

Hai hồ sơ độc lập gồm thiếu 50.000 đồng và thừa 20.000 đồng phải được báo cáo là **thiếu 50.000 đồng, thừa chưa giải thích 20.000 đồng**, không chỉ báo “thiếu ròng 30.000 đồng”. Tổng ròng che khuất trách nhiệm, chủ sở hữu tiền và số hồ sơ còn mở.

## 7. Khoản nộp chưa rõ vận đơn

Khoản tiền đã vào quỹ hoặc tài khoản nhưng chưa có căn cứ phân bổ phải được theo dõi như một khoản tiền có thật, không bị bỏ khỏi báo cáo chỉ vì chưa tìm được vận đơn.

### 7.1. Mức độ tin cậy khi ghép nối

| Dữ kiện | Cách sử dụng phù hợp |
|---|---|
| Mã bảng kê duy nhất, đúng đơn vị và số tiền; bảng kê đã xác nhận; không có xung đột với giao dịch khác | Có thể là căn cứ phân bổ theo quy tắc đã được doanh nghiệp duyệt. |
| Mã vận đơn đúng nhưng số tiền không bằng phần còn phải nộp | Tạo ứng viên và cảnh báo lệch; không cưỡng ép phân bổ toàn bộ. |
| Người nộp, ca, tuyến và thời điểm phù hợp | Hỗ trợ khoanh vùng, không tự chứng minh vận đơn. |
| Chỉ trùng số tiền | Chỉ là dấu hiệu tìm kiếm; không được tự động gắn tiền. |
| Nội dung chuyển có mã vận đơn nhưng mã đó đã đủ tiền hoặc thuộc chủ hàng khác | Chặn phân bổ tự động và yêu cầu kiểm tra xung đột. |

Điều kiện tự động phân bổ phải bao gồm tính duy nhất, tiền đã được xác nhận, nghĩa vụ còn hiệu lực, phạm vi phù hợp và không có cảnh báo chặn. Nếu có nhiều ứng viên, hệ thống phải giữ trạng thái chưa rõ thay vì chọn dòng đầu tiên hoặc dòng có ngày cũ nhất.

### 7.2. Ví dụ hai ứng viên cùng số tiền

Khoản nộp `NP-U01` là 400.000 đồng, nội dung “nộp COD”, không ghi bảng kê. Có hai vận đơn `VD-C` và `VD-D`, mỗi vận đơn còn cần nộp 400.000 đồng trong cùng ngày.

Không được tự ghép `NP-U01` với `VD-C` vì đứng trước trong danh sách. Cần kiểm tra người nộp, phiếu bàn giao, bảng kê hoặc chứng từ nguồn. Trong khi chờ:

- Tiền nhận được: 400.000 đồng, trạng thái đã xác nhận.
- Tiền đã phân bổ của `NP-U01`: 0 đồng.
- Tiền chưa phân bổ của `NP-U01`: 400.000 đồng.
- `VD-C` và `VD-D`: vẫn còn nghĩa vụ chưa được thanh toán bằng khoản nộp này.

Khi có bảng kê hợp lệ chứng minh khoản nộp thuộc `VD-D`, mới phân bổ và cập nhật nghĩa vụ tương ứng. Không thu bổ sung từ `VD-C` chỉ vì hệ thống từng gợi ý ứng viên đó; quyết định thu bổ sung cần kết quả xác minh của hồ sơ riêng.

### 7.3. Tuổi nợ và tuổi khoản nộp khác nhau

Nghĩa vụ chưa nộp được tính tuổi theo quy tắc đến hạn của nghĩa vụ. Khoản nộp chưa phân bổ được tính tuổi từ thời điểm nhận tiền xác nhận hoặc mốc nghiệp vụ đã quy định. Cần nhìn thấy cả hai: một khoản tiền tồn chưa rõ vận đơn lâu ngày có thể giải thích nhiều cảnh báo thiếu đang mở.

## 8. Quy tắc trạng thái và kiểm soát thay đổi

### 8.1. Không gộp trạng thái giao hàng với trạng thái tiền

Một vận đơn có thể đồng thời:

- Logistics: đã giao một phần, phần còn lại đang hoàn.
- Thu từ người nhận: đã thu đủ cho phần giao hợp lệ.
- Bàn giao tiền: đã bàn giao thu ngân.
- Đối soát khoản nộp: mới phân bổ một phần.
- Thanh toán người bán: chưa đủ điều kiện chi trả.

Khoản thiếu tiền không tự biến trạng thái logistics thành “giao thất bại”. Ngược lại, trạng thái logistics “đã giao” không tự biến COD thành “đã nộp đủ”.

### 8.2. Tách trạng thái khoản nộp và trạng thái hồ sơ chênh lệch

**Khoản nộp:** chờ xác nhận → đã xác nhận → chưa phân bổ / phân bổ một phần / phân bổ hết. Một giao dịch bị đảo phải giữ quan hệ với giao dịch gốc và làm thay đổi tiền còn khả dụng theo kết quả đảo đã xác nhận.

**Hồ sơ chênh lệch:** mới phát hiện → đang xác minh → đã xác định nguyên nhân → chờ duyệt xử lý → đang thực hiện → đã giải quyết → đã đóng.

Không bắt buộc hồ sơ nào cũng đi qua cùng một nguyên nhân, nhưng chuyển trạng thái phải có điều kiện. Ví dụ:

| Chuyển trạng thái hoặc hành động | Điều kiện nghiệp vụ tối thiểu |
|---|---|
| Xác nhận khoản nộp | Có xác nhận nhận quỹ hoặc giao dịch ngân hàng hợp lệ; đã kiểm tra trùng. |
| Phân bổ khoản nộp | Có căn cứ liên kết; cùng loại tiền; không vượt tiền khả dụng và nghĩa vụ được phép phân bổ. |
| Kết luận thiếu tiền | Xác định được E, C, phạm vi trách nhiệm, hạn nộp và phần còn chưa giải thích; đã kiểm tra tiền đang luân chuyển và phân bổ sai. |
| Giảm COD phải thu | Có lý do nghiệp vụ, chứng từ và quyền duyệt; không phát sinh chỉ để xóa chênh lệch. |
| Đảo phân bổ | Lưu dòng gốc, lý do, người duyệt nếu cần và liên kết dòng đảo; đánh giá nghĩa vụ được mở lại. |
| Đóng hồ sơ | Hành động xử lý có kết quả xác nhận; số dư được giải thích; lưu cách kết thúc và người duyệt. |

Nếu tiền bị ngân hàng đảo sau khi đã phân bổ, cần tạo ngoại lệ và tính lại nghĩa vụ còn được bảo đảm bởi tiền thực nhận. Nếu tiền đã được chuyển người bán, mở xử lý ảnh hưởng tiếp theo theo chính sách; không tự sửa giao dịch chi trả thành “chưa từng xảy ra”.

### 8.3. Dữ liệu tối thiểu của hồ sơ chênh lệch

Hồ sơ cần lưu mã hồ sơ, loại chênh lệch, khoản nộp, vận đơn và lần giao liên quan, bảng kê, phiên bản số phải thu, E/C/N tại thời điểm phát hiện, phần chưa xác minh, đơn vị tiền tệ, kỳ chốt, người giữ tiền theo từng lần bàn giao, nguồn chứng cứ, người phụ trách, hạn xử lý, quyết định và kết quả thực hiện.

Mỗi thay đổi quan trọng phải trả lời được: **ai làm, lúc nào, đổi từ gì sang gì, vì sao, dựa vào chứng từ nào và ai duyệt**. Không ghi đè bản chụp số liệu lúc phát hiện khi số dư hiện tại đã thay đổi. Cần xem được cả số tại thời điểm chốt và số cập nhật sau điều chỉnh.

## 9. Các ngoại lệ vận hành ảnh hưởng trực tiếp đến đối soát

### Giao một phần

Vận đơn `VD-P01` có hai kiện, phần hàng tương ứng 700.000 đồng và 500.000 đồng. Chính sách của tình huống cho phép nhận một phần và thu đúng phần được nhận. POD xác nhận chỉ giao phần 700.000 đồng, phần còn lại đưa về kho để hoàn.

E của lần giao này là 700.000 đồng nếu căn cứ phân bổ và phê duyệt giao một phần đã hợp lệ, không phải 1.200.000 đồng. Nếu C = 700.000 đồng và N = 650.000 đồng, chênh lệch đang xét là 50.000 đồng ở bước nộp, không phải 550.000 đồng. Phần 500.000 đồng chưa giao không được tạo nghĩa vụ thu từ người nhận cho lần giao đã hoàn tất.

Nếu doanh nghiệp không cho phép giao một phần hoặc chưa có cách xác định COD của phần được nhận, hệ thống phải đưa ca này vào ngoại lệ. BA không được tự đặt quy tắc chia đều COD theo số kiện hay trọng lượng.

### Quét trùng hoặc gửi lại bản tin

Thiết bị gửi lại cùng sự kiện thu hoặc bàn giao vì không nhận được phản hồi. Cần nhận diện bằng định danh sự kiện nguồn và ngữ cảnh nghiệp vụ để lần gửi lại không tạo thu tiền, khoản nộp hoặc nghĩa vụ lần thứ hai. Hai lần quét trên hai kiện khác nhau của cùng vận đơn cũng không tự tạo hai lần thu toàn bộ COD.

Nhật ký vẫn có thể lưu các lần nhận bản tin để vận hành kiểm tra, nhưng sổ nghĩa vụ và tiền không được tăng vì bản tin bị gửi lại. Nếu hai bản tin cùng mã sự kiện lại khác số tiền, phải báo xung đột thay vì im lặng lấy bản đến sau.

### Cập nhật sai thứ tự

Khoản nộp đến hệ thống trước chứng từ thu không đủ để tạo C. Ghi nhận tiền đã nhận và giữ chưa phân bổ hoặc chờ căn cứ phù hợp. Khi chứng từ đến, liên kết và tính lại phần còn thiếu bằng nghiệp vụ có lịch sử. Tương tự, thông báo “đang giao” đến muộn không được đẩy một lần giao đã có POD hợp lệ lùi trạng thái chỉ vì bản tin được nhận sau.

### Mất kết nối

Thông tin thu lưu trên thiết bị cần giữ thời điểm phát sinh, định danh sự kiện và người thực hiện. Khi kết nối lại, việc đồng bộ phải tránh tạo trùng và không tự xem tiền đã nộp. Nếu ca đã chốt, hồ sơ đến muộn phải được đưa vào cơ chế điều chỉnh hoặc mở lại đã quy định, đồng thời giữ nguyên bản chốt trước đó.

### Chốt kỳ trong khi ngân hàng còn chờ xác nhận

Ảnh lệnh chuyển 650.000 đồng lúc cuối ca chưa đủ để đóng hồ sơ thiếu. Báo cáo nên hiển thị riêng tiền đã xác nhận, tiền chờ xác nhận và phần còn phải giải thích. Sau khi ngân hàng xác nhận, mới phân bổ hoặc hoàn tất bước đối soát tương ứng. Không tính cùng khoản tiền ở cả cột “đã nhận” và “đang chuyển”.

## Sản phẩm mẫu: hồ sơ thiếu tiền từ lần giao đến đóng đối soát

### Bối cảnh và dữ kiện đầu vào

Đây là một ca giả lập độc lập với các ca thực hành phía dưới. Đơn hàng `DH-M01` có vận đơn `VD-M01`, gồm kiện `K-M01A` tương ứng 700.000 đồng và `K-M01B` tương ứng 500.000 đồng. Chính sách đã duyệt cho phép giao một phần theo giá trị hàng thực nhận. Ở lần giao `LG-M01` ngày N, người nhận nhận kiện A và trả 700.000 đồng; kiện B được đưa về kho để hoàn. POD và biên nhận thu cùng tham chiếu lần giao này.

Trong ca minh họa, hạn nộp và thời điểm chốt cùng là 17:00 ngày N theo quy tắc nội bộ đã được xác nhận. Nhật ký `EVT-M01` phát sinh lúc 16:40 nhưng thiết bị mất kết nối, nên đến 17:30 mới đồng bộ POD và biên nhận. Thu ngân đã xác nhận phiếu bàn giao `BG-M01` và khoản nhận quỹ `NP-M01` là 650.000 đồng lúc 16:55, đúng bảng kê `BK-M01`; chưa có chứng cứ thu để phân bổ tại thời điểm đó. Sau xác minh đủ nguồn và không có tiền đang luân chuyển khác, 50.000 đồng thực thu còn ở đoạn nhân viên giao nhận chưa bàn giao, không nằm trong trách nhiệm thu ngân đối với 650.000 đồng đã nhận.

### Sản phẩm đầu ra: sổ quyết định và hồ sơ hoàn chỉnh

| Mốc và chứng cứ | Số liệu và trạng thái đầu ra | Quyết định có thể kiểm tra lại |
|---|---|---|
| 16:55: `BG-M01` và `NP-M01` xác nhận 650.000 đồng | Tiền nhận quỹ 650.000; phân bổ 0; chưa phân bổ 650.000; E/C của lần giao chưa được xác minh trên hệ thống | Không suy C = 650.000 và không đánh dấu vận đơn đã nộp đủ. Trách nhiệm giữ 650.000 đã chuyển sang thu ngân theo phiếu xác nhận. |
| 17:00: chốt ca, chứng từ thu chưa đến | Bản chốt thể hiện tiền thật chưa phân bổ 650.000 và nghĩa vụ đang thiếu căn cứ | Giữ bản chốt, chưa kết luận một cá nhân làm thiếu tiền chỉ từ dữ liệu chưa đồng bộ. |
| 17:30: POD và biên nhận của `LG-M01` đến; bảng kê khớp | E = C = 700.000; phân bổ N = 650.000; chưa phân bổ `NP-M01` = 0; E − N = 50.000 | Lập điều chỉnh có liên kết bản chốt; mở `HS-M01` loại thiếu ở bước bàn giao/nộp, số tiền 50.000, giao người phụ trách xác minh theo chính sách. Phần 500.000 chưa giao không phải tiền thiếu. |
| Gửi lại cùng `EVT-M01` sau khi kết nối ổn định | E, C và N giữ nguyên; không sinh thêm biên nhận hoặc phân bổ | Lưu dấu nhận lại, không tạo lần thu hoặc nghĩa vụ thứ hai. Nếu cùng mã nhưng khác số tiền thì chặn tự động và mở xung đột để xác minh. |
| Ngày N+1: `NP-M02` xác nhận 50.000, căn cứ đúng `HS-M01` và bảng kê | Phân bổ thêm 50.000; tổng N = 700.000; cả hai khoản nộp không còn phần chưa phân bổ; số còn xử lý = 0 | Giữ `NP-M01` ở 650.000; ghi khoản nộp mới và thời điểm thực. Người có thẩm quyền kiểm tra kết quả rồi đóng `HS-M01` là thu đủ sau bổ sung, không xóa dấu nộp muộn. |

Hồ sơ `HS-M01` khi đóng phải có liên kết `VD-M01/LG-M01/BK-M01/BG-M01/NP-M01/NP-M02`, bản chốt gốc, bản điều chỉnh sau đồng bộ, nguồn E/C/N, người lập, người duyệt và kết quả nhận đủ 50.000 đồng bổ sung. Mốc hạn xử lý và quyền duyệt là cấu hình theo chính sách, không mặc định từ các con số minh họa này.

Các quyết định thiết kế quan trọng:

1. **Khóa nghĩa vụ ở lần giao và phần hàng hợp lệ:** đơn hàng, hai kiện và vận đơn chỉ liên kết ngữ cảnh; không tạo hai nghĩa vụ thu toàn bộ khi quét hai kiện. Nhờ vậy E = 700.000 thay vì 1.200.000 hoặc bị nhân đôi.
2. **Tách tiền nhận khỏi tiền được phép phân bổ:** xác nhận quỹ chứng minh đã nhận 650.000, còn POD và biên nhận xác định C. Nhờ đó tiền có thật vẫn hiện trên báo cáo trong lúc chứng từ thu chưa đến, nhưng không bị gán tùy tiện.
3. **Tách thời điểm phát sinh, nhận dữ liệu và chốt:** đồng bộ muộn tạo bản điều chỉnh truy vết được, không ghi đè bản chốt. Khoản nộp bổ sung là giao dịch mới nên vẫn xác định được đoạn giữ tiền và độ trễ thực tế.
4. **Đóng theo kết quả thay vì lời hứa:** chỉ khi `NP-M02` đã xác nhận, phân bổ hợp lệ và được kiểm tra quyền duyệt mới đóng. Nếu mới có ảnh lệnh chuyển 50.000 thì hồ sơ vẫn đang thực hiện, không ghi đã thu đủ.

Tiêu chí nghiệm thu mẫu theo Given–When–Then:

- **AC-M1:** Cho trước `NP-M01` đã xác nhận nhưng chưa có POD/biên nhận, khi chốt lúc 17:00, thì hiển thị 650.000 chưa phân bổ, C chưa xác minh và không tự đóng nghĩa vụ.
- **AC-M2:** Cho trước bản chốt và chứng từ đến muộn của `LG-M01`, khi xác minh phần giao 700.000 và C = 700.000, thì tạo điều chỉnh có lịch sử, phân bổ 650.000 và mở phần thiếu 50.000; không tạo thiếu 550.000.
- **AC-M3:** Cho trước `EVT-M01` đã xử lý, khi nhận lại cùng nội dung và định danh, thì số tiền và số nghĩa vụ không đổi; bản tin cùng mã khác tiền bị đánh dấu xung đột.
- **AC-M4:** Cho trước `HS-M01` đang mở 50.000, khi `NP-M02` được xác nhận và phân bổ đúng phần còn thiếu, thì tổng N bằng 700.000 và hồ sơ đủ điều kiện kiểm tra đóng; số và ngày của `NP-M01` không đổi.

## Lỗi thường gặp và cách sửa

| Biểu hiện hoặc cách làm sai | Nguyên nhân và hệ quả vận hành | Cách sửa cụ thể |
|---|---|---|
| Thấy khoản nộp 650.000 thì đặt C = 650.000 | Trộn chứng cứ thu với chứng cứ nhận quỹ; che mất 50.000 chưa bàn giao khi thực thu là 700.000 | C lấy từ chứng cứ thu hợp lệ; chưa có thì giữ chưa xác minh. Theo dõi khoản 650.000 riêng đến khi đủ căn cứ phân bổ. |
| Dùng toàn bộ 1.200.000 làm E dù chỉ giao phần 700.000 được duyệt | Đồng nhất đơn hàng/vận đơn với phần giao; sinh thiếu giả 500.000 | Liên kết E với phần hàng được nhận và phiên bản COD của lần giao; phần đang hoàn theo dõi riêng. |
| Gán khoản 400.000 cho vận đơn đầu tiên trong hai ứng viên | Dùng trùng số tiền thay cho chứng cứ; một nghĩa vụ được xóa thiếu sai và nghĩa vụ kia bị đòi sai | Giữ 400.000 chưa phân bổ, thu thập bảng kê hoặc phiếu bàn giao đủ phân biệt rồi mới ghép. |
| Nộp 500.000 cho nghĩa vụ 480.000 rồi chuyển hết cho người bán | Trộn tiền rõ nguồn với phần thừa chưa rõ; chi trả sai chủ thể | Chỉ phân bổ 480.000; để 20.000 chờ xác minh. Chỉ hoàn hoặc phân bổ tiếp khi có căn cứ và quyền duyệt. |
| Nhập lại giao dịch đã có từ sao kê hoặc xử lý lại lượt quét gửi lại | Không đối chiếu định danh nguồn và ngữ cảnh; tạo tiền hoặc nghĩa vụ không có thật | Kiểm tra mã nguồn, quỹ/tài khoản nhận và loại tiền; cùng sự kiện hợp lệ chỉ tác động một lần, cùng mã khác nội dung đưa vào xung đột. |
| Sửa khoản nộp gốc từ 650.000 thành 700.000 sau khi nhận bù | Muốn hết cảnh báo bằng ghi đè; mất ngày nộp thật, khó xác định trách nhiệm và quá hạn | Giữ nguyên khoản gốc, tạo khoản bổ sung 50.000, liên kết hồ sơ và phân bổ theo chứng cứ mới. |
| Lấy bản tin đến sau làm sự thật cuối cùng hoặc ghi đè bản chốt | Bỏ qua thời điểm nghiệp vụ và mất kết nối; lùi trạng thái giao hợp lệ hoặc làm báo cáo đã duyệt thay đổi không dấu vết | Giữ thời điểm phát sinh/ghi nhận, kiểm tra lần giao và quan hệ sự kiện; dùng điều chỉnh có phiên bản sau chốt, không tự hồi trạng thái. |

## Bài thực hành

Các ca dưới đây độc lập, không cộng gộp hoặc bù trừ giữa các ca. Với mỗi bài, nộp bảng E, C, N, phần chưa phân bổ và phần còn xử lý; ghi rõ chứng cứ và hành động tiếp theo. Khi chưa có dữ kiện xác minh, ghi “chưa xác minh” thay vì tự đặt bằng 0. Các bài tăng từ tính chênh lệch đến xử lý mơ hồ và sửa quy tắc báo cáo.

### Đề bài

1. **Bài 1 — Ca A, nộp thiếu:** `VD-A` có POD và biên nhận xác nhận giao đủ, E = C = 700.000 đồng. Theo bảng kê của ca đã đến hạn nộp, người đang giữ tiền chưa có phiếu bàn giao nào khác. Khoản nộp `NP-A1` đã được xác nhận 650.000 đồng, đúng bảng kê. Chưa tìm thấy khoản nộp hoặc chứng từ luân chuyển bổ sung. Yêu cầu thêm: mô tả các bản ghi phải tạo và phải giữ nguyên nếu ngày hôm sau nhận khoản nộp bổ sung đã xác nhận 50.000 đồng.

2. **Bài 2 — Ca B, nộp dư so với bảng kê:** `VD-B` có E = C = 480.000 đồng. Thu ngân xác nhận `NP-B1` là 500.000 đồng, chỉ có bảng kê cho `VD-B`, chưa có chứng cứ về nguồn của 20.000 đồng còn lại. Yêu cầu thêm: chỉ rõ số tối đa được phân bổ cho nghĩa vụ của VD-B và vì sao chưa được hoàn phần dư cho người nộp.

3. **Bài 3 — Ca C, không rõ vận đơn:** `NP-C1` đã được ngân hàng xác nhận 400.000 đồng, không có mã bảng kê. Hai vận đơn `VD-C1` và `VD-C2` của cùng ngày đều còn cần nộp 400.000 đồng. Không có dữ kiện nào khác để phân biệt. Yêu cầu thêm: nêu một điều kiện chặn tự động phân bổ và hai chứng từ có thể giúp phân biệt ứng viên.

4. **Bài 4 — Ca D, sai kỳ vọng do giao một phần:** theo chính sách đã cho phép, `VD-D` gồm hai kiện tương ứng hai phần giá trị 700.000 và 500.000 đồng; lần giao này giao phần hàng 700.000 đồng, phần 500.000 đồng chưa giao đang hoàn. POD và biên nhận thực thu xác nhận 700.000 đồng. Khoản nộp xác nhận đúng vận đơn là 700.000 đồng. Một báo cáo vẫn lấy tổng 1.200.000 đồng của cả vận đơn làm số phải thu ở lần giao này. Yêu cầu thêm: viết một tiêu chí Given–When–Then cho báo cáo sửa đúng và một tiêu chí chống nhân đôi COD khi quét lại hai kiện.

<details>
<summary>Đáp án gợi ý bài thực hành 1–4</summary>

### Tự đối chiếu

| Bài | Kết luận từ dữ kiện đã có | Hành động đúng phạm vi |
|---|---|---|
| 1 — A | E = C = 700.000; N = 650.000; NP-A1 chưa phân bổ = 0; còn 50.000 đồng phải xử lý tại đoạn giữ/nộp tiền, không lệch tại người nhận. | Mở hồ sơ thiếu 50.000 đồng, xác minh và xử lý trách nhiệm theo chứng cứ; giữ nguyên số thực thu 700.000 đồng và khoản nộp 650.000 đồng. |
| 2 — B | E = C = N = 480.000; còn xử lý với nghĩa vụ VD-B = 0; NP-B1 còn chưa phân bổ 20.000. Chưa đủ căn cứ nói người nhận bị thu thừa. | Tách phần chưa phân bổ và xác minh; không tăng COD hoặc tự hoàn cho người nộp. |
| 3 — C | NP-C1 có 400.000 tiền thật; phân bổ 0; chưa phân bổ 400.000. Mỗi vận đơn vẫn còn cần nộp 400.000; chưa đủ dữ kiện xác định riêng E/C. | Giữ toàn bộ chưa phân bổ, yêu cầu chứng từ; không chọn ngẫu nhiên một vận đơn. |
| 4 — D | Theo giả định được phép của đề bài, E = C = N = 700.000; khoản nộp chưa phân bổ = 0; không thiếu tiền của lần giao. | Sửa logic báo cáo theo phần giao hợp lệ qua quy trình thay đổi; giữ dấu vết báo cáo cũ và không ghi nhận 500.000 đồng là khoản thiếu. |

Ở ca A, khoản nộp bổ sung phải là một giao dịch mới 50.000 đồng, được liên kết với khoản thiếu. Khi xác nhận và phân bổ xong, tổng N = 650.000 + 50.000 = 700.000 đồng. Đóng hồ sơ sau khi kiểm tra kết quả và thẩm quyền. Không sửa `NP-A1` thành 700.000 đồng, không sửa thời điểm nộp cũ để che việc nộp bổ sung muộn.

Bài 2 không cho phép hoàn 20.000 đồng cho người nộp vì chưa chứng minh người đó có quyền nhận lại tiền; giới hạn phân bổ cho VD-B là 480.000, không phải số tiền khoản nộp 500.000. Bài 3 phải chặn tự động khi có nhiều ứng viên không có căn cứ phân biệt; bảng kê có xác nhận và phiếu bàn giao có tham chiếu vận đơn là hai chứng từ cần tìm, không tự giả định chúng đã tồn tại.

Bài 4 có thể nghiệm thu như sau: **Given** chính sách giao một phần đã duyệt, POD/biên nhận 700.000 và khoản nộp 700.000, **When** chạy lại báo cáo cho lần giao, **Then** E = C = N = 700.000, thiếu = 0 và phần 500.000 đang hoàn không bị tính là thiếu. Tiêu chí quét lại: **Given** nghĩa vụ của lần giao đã có, **When** nhận lại cùng sự kiện quét hai kiện, **Then** không tạo thêm E, C hoặc khoản phân bổ; chỉ cập nhật dấu vết nhận lại, vì kiện hàng không phải nghĩa vụ thu mới.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao khoản nộp chưa rõ vận đơn vẫn phải xuất hiện trong báo cáo tiền đã nhận nhưng không được làm giảm tùy ý công nợ của vận đơn?
2. “C chưa xác minh” khác “C = 0” thế nào khi thiết bị giao nhận mất kết nối?
3. Phiếu bàn giao được bên nhận xác nhận thay đổi trách nhiệm giữ tiền ra sao, và vì sao không phải một lần thu mới từ người nhận?
4. Khi chỉ trùng số tiền nhưng có hai vận đơn ứng viên, điều gì còn thiếu để cho phép phân bổ?
5. Nếu ngân hàng đảo một khoản nộp đã được phân bổ hết, hệ thống phải giữ lịch sử nào và xem lại trạng thái tiền nào?
6. Vì sao không thể dùng một con số thiếu ròng để thay thế hai hồ sơ thiếu tiền và thừa chưa rõ nguồn độc lập?

<details>
<summary>Đáp án gợi ý câu hỏi tự kiểm tra 1–6</summary>

1. Xác nhận quỹ hoặc ngân hàng chứng minh có tiền thật; căn cứ liên kết mới chứng minh tiền thuộc nghĩa vụ nào. Vì thế phải ghi nhận tiền nhưng để chưa phân bổ đến khi đủ chứng cứ, tránh xóa thiếu sai và vẫn nhìn thấy tiền tồn.
2. Chưa xác minh là thiếu dữ liệu đáng tin cậy; bằng 0 là đã có căn cứ xác nhận không thu được tiền. Gán 0 khi chưa đồng bộ có thể tạo thiếu giả và quy sai trách nhiệm; cần chờ chứng từ hoặc đưa vào xác minh.
3. Trách nhiệm với số đếm đã xác nhận chuyển sang bên nhận theo quy tắc bàn giao. Đây là chuyển người giữ cùng một khoản tiền, không phải người nhận hàng trả tiền lần nữa, nên không tăng C lần thứ hai.
4. Cần chứng cứ đủ phân biệt như bảng kê được xác nhận, phiếu bàn giao hoặc tham chiếu nguồn duy nhất, cùng phạm vi và không xung đột. Số tiền giống nhau chỉ giúp tìm ứng viên, không xác định chủ thể tiền.
5. Giữ khoản nộp gốc, dòng phân bổ, giao dịch đảo có liên kết và lý do/thẩm quyền. Phải tính lại tiền còn hiệu lực, nghĩa vụ còn được bảo đảm và mở ngoại lệ khi cần; không tiếp tục giữ nhãn đã nộp đủ khi căn cứ tiền đã mất hiệu lực.
6. Thiếu và thừa có thể thuộc người giữ, kỳ hoặc chủ hàng khác nhau. Tổng ròng làm mất nguồn tiền, quyền sở hữu và trách nhiệm xử lý; phải giữ số thiếu và số thừa gộp theo từng loại cùng hồ sơ gốc.

</details>

## 10. Tiêu chí nghiệm thu cho các điểm dễ sai

Các tiêu chí dưới đây kiểm tra hành vi vận hành và kiểm soát tiền, không chỉ kiểm tra màn hình có hiển thị cảnh báo hay không.

1. **Khoản nộp chỉ rõ một phần:** Với khoản nộp 500.000 đồng và nghĩa vụ được chứng minh 480.000 đồng, sau phân bổ hệ thống thể hiện 480.000 đồng đã phân bổ và 20.000 đồng chưa phân bổ; không tạo số dư âm và không tự chuyển hết 500.000 đồng cho người bán.
2. **Cùng số tiền, nhiều ứng viên:** Với một khoản nộp 400.000 đồng và hai nghĩa vụ cùng số tiền nhưng không có tham chiếu phân biệt, không vận đơn nào được tự động đánh dấu nộp đủ; danh sách ngoại lệ hiển thị khoản tiền chưa phân bổ.
3. **Nộp bổ sung:** Với khoản thiếu 50.000 đồng đã mở, khi khoản nộp bổ sung đúng nguồn được xác nhận, tổng phân bổ tăng đúng 50.000 đồng; bản ghi nộp ban đầu và thời điểm quá hạn vẫn truy được.
4. **Giao một phần:** Với tình huống giao hợp lệ 700.000 đồng trên tổng hàng 1.200.000 đồng, báo cáo chỉ dùng 700.000 đồng làm số phải thu của lần giao; phần chưa giao được theo dõi logistics riêng và không tạo thiếu tiền giả 500.000 đồng.
5. **Quét hoặc bản tin trùng:** Gửi lại cùng sự kiện ba lần không tạo thêm nghĩa vụ thu, biên nhận tiền hoặc phân bổ. Các lần nhận lại và xung đột nếu có vẫn tra được.
6. **Thiếu chứng từ thu:** Khi khoản nộp đến trước POD hoặc biên nhận thu, hệ thống không mặc định C bằng số đã nộp; dữ liệu vẫn ở trạng thái chờ căn cứ và được xử lý khi chứng từ hợp lệ đến.
7. **Đồng bộ muộn sau mất kết nối:** Một sự kiện phát sinh trước chốt nhưng đến sau chốt được nhận diện là cập nhật muộn; bản báo cáo đã duyệt không bị âm thầm thay đổi và không tạo tiền thu lần hai.
8. **Phân bổ vượt mức hoặc đồng thời:** Hai người cùng thao tác không được cùng dùng một phần tiền còn lại. Sau xử lý, tổng các dòng còn hiệu lực không vượt khoản nộp còn hiệu lực; người thất bại nhận được thông báo và dữ liệu mới nhất để xử lý tiếp.
9. **Giao dịch đảo:** Khi khoản nộp đã phân bổ bị đảo có xác nhận, hệ thống liên kết giao dịch đảo với gốc, cập nhật tiền khả dụng và mở ngoại lệ cần xử lý; không xóa lịch sử phân bổ hoặc giữ nhãn “đã nộp đủ” sai căn cứ.
10. **Đóng hồ sơ thiếu chứng cứ:** Người chỉ có quyền lập không thể tự duyệt giảm nghĩa vụ; lệnh hoàn hoặc lời hứa nộp bổ sung chưa có kết quả không đủ để đóng hồ sơ là đã giải quyết.

## 11. Theo dõi hiệu quả mà không làm mất dấu tiền

Báo cáo vận hành nên tách ít nhất: tiền phải thu đã xác định, tiền thực thu đã xác minh, tiền đã nhận xác nhận, tiền đã phân bổ, tiền đang luân chuyển, thiếu đến hạn, thừa chưa rõ nguồn và tiền chưa rõ vận đơn. Các nhãn này có thể thuộc những chiều theo dõi khác nhau, nên phải định nghĩa rõ để không cộng trùng vào một tổng tiền.

Theo dõi thêm tuổi hồ sơ, thời gian tìm được vận đơn cho khoản nộp, số lần phân bổ bị đảo và tỷ lệ chênh lệch do dữ liệu trùng hoặc đến muộn. Cần tách hồ sơ đóng do thu đủ với hồ sơ đóng do quyết định điều chỉnh hay xử lý tổn thất. Đếm tất cả là “đã xử lý” sẽ làm mất ý nghĩa kiểm soát thu hộ.

Một hồ sơ đối soát tốt không chỉ kết thúc bằng số chênh lệch bằng 0. Nó phải giải thích được nguồn tiền, phần hàng và lần giao liên quan, các lần chuyển trách nhiệm giữ tiền, quyết định xử lý và bằng chứng kết quả. Đó là căn cứ để vận hành giao nhận, thu ngân và bộ phận đối soát cùng hiểu một sự thật, kể cả khi dữ liệu đến trùng, đến muộn hoặc chưa đủ.

## Checklist nghiệm thu

- [ ] Mỗi dòng đối soát xác định được vận đơn, lần giao, phần hàng được nhận và phiên bản COD có hiệu lực; không nhân nghĩa vụ theo số kiện.
- [ ] E, C và N có nguồn chứng cứ riêng; trạng thái chưa xác minh không bị chuyển ngầm thành 0.
- [ ] Tổng phân bổ còn hiệu lực cộng phần chưa phân bổ bằng số tiền khoản nộp còn hiệu lực, với cùng đơn vị tiền tệ.
- [ ] Khoản nộp thiếu tham chiếu hoặc có nhiều ứng viên bị giữ chưa phân bổ, không tự chọn theo thứ tự danh sách hay số tiền trùng.
- [ ] Thiếu tại người nhận, thiếu khi giữ/nộp và thừa chưa rõ nguồn được phân loại riêng; đã loại trừ tiền đang luân chuyển trước khi kết luận quá hạn.
- [ ] Phiếu bàn giao có xác nhận bên nhận và số kiểm đếm; trách nhiệm giữ tiền truy được qua từng đoạn, không thu trùng khi bàn giao.
- [ ] Giao một phần được đối chiếu với chính sách và POD; phần đang hoàn không sinh thiếu giả trong lần giao đã xong.
- [ ] Kiểm thử gửi lại cùng sự kiện không tăng nghĩa vụ hoặc tiền; cùng mã khác nội dung phải mở xung đột.
- [ ] Kiểm thử dữ liệu đến sai thứ tự và mất kết nối giữ đúng thời điểm phát sinh/ghi nhận, không lùi trạng thái giao hợp lệ và không ghi đè bản chốt.
- [ ] Nộp bổ sung, đảo phân bổ và giao dịch ngân hàng đảo đều tạo liên kết với gốc; không xóa dấu vết số tiền hoặc thời điểm cũ.
- [ ] Đóng hồ sơ cần kết quả thực nhận/hoàn hoặc quyết định xử lý được duyệt; người lập không tự duyệt giảm nghĩa vụ trái quyền.
- [ ] Báo cáo tách tiền đã nhận, tiền chưa phân bổ, tiền chờ xác nhận, thiếu và thừa để không cộng trùng hoặc che khuất bằng tổng ròng; quyền xem chứng từ không lộ dữ liệu ngoài vụ việc.

## Tài liệu tham khảo

Các nguồn chính thức dưới đây dùng để tra cứu quy định dịch vụ và chuẩn dữ liệu; thời hạn, phí và trách nhiệm áp dụng phải đối chiếu hợp đồng cùng chính sách hiện hành của doanh nghiệp. Các con số, mốc chốt và quyền xử lý trong ca minh họa không phải quy định chung của các đơn vị này. Liên kết trang gốc được dùng khi cần tra đúng phiên bản tài liệu hoặc mục dịch vụ.

1. [Vietnam Post — Cổng thông tin chính thức](https://vietnampost.vn/): Tra cứu dịch vụ phát hàng thu tiền COD và điều kiện dịch vụ liên quan đến thu, chuyển trả tiền; dùng để đặt câu hỏi xác nhận phạm vi nghĩa vụ và chứng từ đối soát của hợp đồng.
2. [GHN — Cổng thông tin chính thức](https://ghn.vn/): Tra cứu thông tin dịch vụ COD, hỗ trợ đối soát và quy định thanh toán để kiểm tra mốc chuyển tiền, khoản tiền chờ xử lý và kênh xác minh theo hợp đồng áp dụng.
3. [Giao Hàng Tiết Kiệm — Cổng thông tin chính thức](https://ghtk.vn/): Tra cứu dịch vụ thu hộ và thông tin hỗ trợ đối soát, dùng để xác nhận cách theo dõi vận đơn, tiền thu hộ và hồ sơ khi có sai lệch; không lấy quy định một hãng làm mặc định cho hãng khác.
4. [GS1 — EPCIS và Core Business Vocabulary](https://www.gs1.org/standards/epcis): Tra cứu chuẩn sự kiện truy xuất, định danh đối tượng và thời điểm sự kiện để thiết kế chuỗi chứng cứ quét mã/bàn giao. Chuẩn này hỗ trợ truy vết hàng hóa, không thay thế chứng từ nhận tiền hoặc tự quy định cách phân bổ COD.
