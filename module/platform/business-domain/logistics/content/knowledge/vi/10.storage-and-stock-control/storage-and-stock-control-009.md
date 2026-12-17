# Điều chỉnh tồn kho với lý do và bằng chứng được phê duyệt

> Một chênh lệch giữa số đếm và số trên hệ thống cần được giải thích theo đúng phần hàng và mốc đối chiếu trước khi làm thay đổi tồn. Phê duyệt cho phép ghi một nghiệp vụ có phạm vi xác định; nó không biến hàng chưa tìm thấy thành hàng đã tìm thấy, không xóa lịch sử sai và không tự giải quyết nghĩa vụ giao hàng hoặc tiền thu hộ.

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân loại một chênh lệch thành nghiệp vụ nguồn đến muộn, sai số lượng còn lại hoặc thay đổi chất lượng, theo đúng chủ hàng, lô, vị trí và đơn vị.
2. Tính lượng điều chỉnh tại mốc đếm bằng cách đối chiếu số đếm với các biến động có căn cứ, đồng thời giữ riêng mốc sự việc và mốc biết dữ liệu.
3. Lập hồ sơ đề nghị có lượng, lý do, bằng chứng, phiên bản và phạm vi quyền để người khác kiểm lại quyết định được duyệt.
4. Thiết kế điều kiện thực hiện và đọc lại cho trường hợp gửi trùng, mất phản hồi, thay đổi nền tồn hoặc thành công một phần.
5. Xử lý tìm lại hàng bằng một chuỗi sửa sai có liên kết, không khôi phục hai lần và không dùng điều chỉnh kho để bù chênh lệch giao nhận hay COD.

Trong kho logistics, thao tác “điều chỉnh cho khớp” có thể che mất một lần chuyển vị trí chưa đồng bộ, ghi giảm nhầm hàng của chủ khác hoặc khiến cùng một kiện được xuất hai lần. Ngược lại, trì hoãn mọi điều chỉnh đến khi điều tra xong toàn bộ nguyên nhân cũng có thể làm hệ thống tiếp tục phân bổ lượng không còn đủ căn cứ để cấp.

Bài học xây dựng quy trình chốt đúng lượng điều chỉnh, đúng lý do, đúng quyền và đúng bằng chứng. Mã, số lượng, thời điểm, hạn mức và chính sách dưới đây thuộc một doanh nghiệp giả định để học nghiệp vụ; không phải định mức kế toán, quy tắc bồi thường hay cấu hình bắt buộc của một sản phẩm phần mềm.

## 1. Xác định đang điều chỉnh điều gì

“Tồn kho” không phải một con số chung của cả nhà kho. Trước khi lập đề nghị, phải xác định tối thiểu **chủ hàng, mã hàng, đơn vị tính, kho, vị trí, lô hoặc cá thể nếu quản lý, và trạng thái hàng đang bị tác động**. Nếu một dòng không chỉ ra được phần hàng đó, người duyệt chưa thể biết điều chỉnh có đúng phạm vi không.

| Tình huống phát hiện | Quyết định nghiệp vụ cần xem xét | Điều không được làm thay |
|---|---|---|
| Kiểm lại xác nhận còn thiếu hai sản phẩm, chưa có giao dịch hợp lệ giải thích | Đề nghị giảm tồn theo chênh lệch đã xác minh, giữ hồ sơ tìm nguyên nhân | Chọn bừa lý do mất cắp hoặc coi đề nghị là kết luận bồi thường |
| Hàng đã từ B1 sang B2 nhưng giao dịch chưa được chấp nhận | Hoàn tất hoặc sửa nghiệp vụ chuyển vị trí có căn cứ | Ghi giảm B1 và tăng B2 như hai khoản thừa thiếu độc lập |
| Hàng vẫn có mặt nhưng bị móp, chờ quyết định | Ghi tình trạng, chặn cấp dùng và hồ sơ xử lý đúng lượng | Ghi giảm số lượng thực giữ để làm mất dấu hàng hỏng |
| Khách A và khách B dùng cùng mã sản phẩm | Xác minh chủ theo hồ sơ và xử lý đúng phạm vi quyền | Bù thiếu của A bằng lượng thừa của B |
| Thiết bị nhập ba thùng thành ba chiếc | Sửa căn cứ đơn vị hoặc giao dịch nguồn theo quy trình | Ghi tăng số chiếc mà không liên hệ lỗi quy đổi |
| Hàng đã giao khách, POD tải lên muộn | Xác minh kết quả lần giao và cập nhật lớp thông tin tương ứng | Tăng tồn kho vì màn hình chưa có POD |
| Một giao dịch giảm tồn đã được thực hiện, thiết bị gửi lại | Trả cùng kết quả đã ghi và giữ dấu vết lần gửi | Áp lượng giảm lần thứ hai |

Cần tách bốn lớp kết quả:

- **Quan sát vật lý:** đã đếm hoặc tìm thấy gì, ở đâu, lúc nào và kiểm đến mức nào.
- **Kết luận đối chiếu:** phần nào giải thích được bằng giao dịch có căn cứ, phần nào còn chênh.
- **Quyền ghi điều chỉnh:** ai cho phép ghi lượng nào theo hồ sơ và phiên bản nào.
- **Kết quả đã thực hiện:** nghiệp vụ nào đã được ghi thành công và đã ảnh hưởng đến những phần tồn nào.

Ví dụ “đã duyệt giảm hai chiếc” chưa trả lời được giao dịch đã ghi hay chưa. “Đã ghi giảm hai chiếc” chưa trả lời được phần hàng thiếu đã được tìm lại hay trách nhiệm của bên nào đã được xác định.

## 2. Đối chiếu tại cùng một phạm vi và mốc thời gian

Phép trừ có ý nghĩa khi hai vế cùng đối tượng, đơn vị và thời điểm:

```text
Chênh lệch chưa giải thích tại mốc T
= Lượng vật lý đã xác minh tại T
- Lượng theo hồ sơ sau khi đối chiếu các biến động có căn cứ tới T
```

Không lấy số đếm lúc 09:00 trừ trực tiếp tồn hiện tại lúc 10:30 nếu trong khoảng đó đã có xuất, nhận hoặc di chuyển. Cũng không tự đưa mọi bản tin đến muộn vào lượng đối chiếu: phải kiểm nó mô tả sự việc thực sự xảy ra trước hay sau mốc đếm, đúng mã và đã được chấp nhận hay chưa.

Trước một lần đếm, doanh nghiệp có thể tạm chặn công việc trên phạm vi đếm hoặc cho hoạt động có kiểm soát kèm nhật ký cầu nối. Chọn phương án nào phải được quy định rõ cho tình huống. Một trạng thái “đang kiểm kê” chỉ có giá trị nếu biết thao tác nào bị chặn, ai được xử lý công việc đang dở và phần hàng nào vẫn được đi tiếp.

### 2.1. Các mốc cần giữ riêng

| Mốc | Ý nghĩa | Ví dụ |
|---|---|---|
| Mốc sự việc | Khi hàng được kiểm, chuyển hoặc giao thực tế theo bằng chứng | Hai bên xác nhận chuyển B1 sang B2 lúc 08:35 |
| Mốc dữ liệu được nhận | Khi hệ thống nhận bản tin hoặc tệp | Thiết bị gửi thành công lúc 10:10 |
| Mốc kiểm nhận | Khi người có quyền xác minh và chấp nhận dữ kiện | Hồ sơ chuyển được chấp nhận lúc 10:20 |
| Mốc đếm | Thời điểm tồn vật lý mà cuộc đếm mô tả | 09:00 |
| Mốc phê duyệt | Khi người có quyền duyệt đúng đề nghị | 11:00 |
| Mốc thực hiện | Khi nghiệp vụ điều chỉnh được ghi thành công | 11:02 |
| Mốc chốt báo cáo | Giới hạn dữ liệu được dùng cho một báo cáo | Báo cáo lập theo dữ liệu biết tới 09:15 |

Báo cáo “biết tới 09:15” có thể ghi một chênh lệch đang chờ giải thích. Báo cáo hồi cứu lập sau 10:20 có thể kết luận một phần chênh do chuyển vị trí xảy ra trước lần đếm. Hai báo cáo không nên bị sửa lặng lẽ thành giống nhau. Cần giữ loại báo cáo, mốc dữ liệu và căn cứ khiến kết luận thay đổi.

### 2.2. Kiểm theo tập định danh, không theo số lượt quét

Với hàng quản lý theo số sê ri, phải đối chiếu **tập cá thể**. Mười lượt đọc chỉ chín số sê ri khác nhau không chứng minh có mười sản phẩm. Một mã bị gắn lên hai vật thể cần hồ sơ xung đột nhận diện, không được tự gộp thành một vật thể hoặc tự tạo thêm cá thể cho đủ số đếm.

Với hàng theo lô, cùng tổng 100 chiếc có thể gồm thừa năm ở L1 và thiếu năm ở L2. Bù hai phần thành chênh lệch bằng không sẽ làm sai khả năng đáp ứng yêu cầu theo lô, truy vết và hàng đang chờ kiểm. Với hàng quản lý bằng bao hoặc pallet, xác nhận đơn vị chứa còn niêm phong phải giữ đúng mức kiểm; không coi nó là bằng chứng đã mở đếm mọi món bên trong.

## 3. Chọn lý do đủ cụ thể nhưng không kết luận vượt chứng cứ

Lý do điều chỉnh nên giải thích **vì sao nghiệp vụ được phép ghi**, đồng thời tách nguyên nhân đã xác minh khỏi nguyên nhân đang điều tra. Không ép nhân viên chọn một nguyên nhân chắc chắn khi bằng chứng mới chỉ chứng minh lượng thiếu.

Có thể dùng một bộ lý do phục vụ vận hành như sau. Đây là danh mục minh họa, cần được doanh nghiệp phê duyệt theo loại nghiệp vụ thực sự sử dụng.

| Nhóm lý do | Bằng chứng tối thiểu trong mô hình học tập | Cách diễn đạt phù hợp | Lưu ý |
|---|---|---|---|
| Thiếu sau kiểm lại | Phiếu đếm độc lập, cùng phạm vi, đã rà giao dịch và công việc mở | “Thiếu hai chiếc tại phạm vi đã kiểm; nguyên nhân chưa xác định” | Không tự gọi là gian lận, mất trên vận chuyển hoặc lỗi của một nhân viên |
| Thừa đã xác minh danh tính | Mã hàng/chủ/lô đúng, quan sát thật, đã kiểm nguồn nhận và nhãn trùng | “Phát hiện phần hàng chưa có trong lượng ghi nhận, chờ/đã chấp nhận nguồn” | Không tự cộng hàng chưa rõ chủ vào nguồn khả dụng |
| Sửa giao dịch ghi trùng | Chỉ ra giao dịch gốc, bản trùng và ảnh hưởng đã ghi | “Bù tác động lần ghi thứ hai của cùng nghiệp vụ” | Không xóa cả giao dịch đúng đầu tiên |
| Sửa quy đổi đơn vị | Bằng chứng đơn vị gốc, quy cách áp dụng và lượng đã ghi | “Sửa từ hai thùng quy cách 12 chiếc sang 24 chiếc” | Phải kiểm quan hệ với các giao dịch đã phát sinh tiếp theo |
| Tìm lại sau điều chỉnh thiếu | Liên kết điều chỉnh giảm trước đó và bằng chứng phần tìm lại | “Tìm lại đúng hai chiếc của hồ sơ thiếu đã ghi giảm” | Chỉ một cách khôi phục được duyệt; tránh vừa đảo giảm vừa tăng tìm lại |
| Xử lý hủy hàng đã có quyết định | Danh sách đúng phần hàng, quyết định và bằng chứng thực hiện theo quy trình | “Ghi giảm theo hồ sơ xử lý đã hoàn tất” | Quyết định dự kiến hủy chưa chứng minh hàng đã ra khỏi nhận giữ |

Một danh mục quá chung như “khác” khiến thống kê khó dùng. Một danh mục quá suy diễn như “nhân viên làm mất” khi chưa điều tra xong lại làm dữ liệu mang kết luận sai. Cách thiết kế tốt là có **mã nghiệp vụ**, **trạng thái xác minh nguyên nhân**, **diễn giải có cấu trúc** và **hồ sơ tiếp theo**.

Không mặc định lý do nào cũng cùng đường phê duyệt. Điều chỉnh số lượng, chuyển vị trí, thay trạng thái chất lượng, thay chủ theo hồ sơ và ghi nhận giá trị có thể cần các thẩm quyền khác nhau. Người phụ trách nhận giữ không tự có quyền sửa chủ hàng hoặc quyết định bồi thường.

## 4. Hồ sơ đề nghị phải khóa đúng lượng và bằng chứng

Một yêu cầu “giảm tồn SKU NB-A hai chiếc vì kiểm thiếu” chưa đủ. Người duyệt cần thấy **phần nào, trước bao nhiêu, đối chiếu với mốc nào, tính ra hai chiếc như thế nào và còn hồ sơ nào đang mở**.

| Nhóm thông tin | Nội dung cần có | Mục đích kiểm |
|---|---|---|
| Danh tính đề nghị | Mã, phiên bản, người lập, thời điểm, liên kết kiểm đếm | Không nhầm phiên bản sửa hoặc bản gửi lại |
| Phạm vi tồn | Chủ hàng, sản phẩm, lô/cá thể, đơn vị, kho, vị trí và trạng thái | Chỉ tác động phần đã được duyệt |
| Căn cứ trước điều chỉnh | Lượng hồ sơ, mốc đếm, số đếm, biến động cầu nối đã xác minh | Kiểm lại phép tính chênh lệch |
| Lượng đề nghị | Dấu tăng/giảm, số lượng, cơ sở quy đổi và lượng sau dự kiến | Tránh nhập ngược dấu hoặc sai đơn vị |
| Lý do | Mã nghiệp vụ, điều đã biết, điều chưa biết | Không biến nghi vấn thành kết luận |
| Chứng cứ | Phiếu đếm, kiểm lại, mã kiện/thùng, ảnh nếu phù hợp, xác nhận bàn giao, tham chiếu nhật ký | Truy về nguồn thay vì chỉ đọc diễn giải |
| Ảnh hưởng | Đơn đang giữ hàng, công việc lấy/đóng, phần bị chặn, báo cáo đã gửi | Không cho tồn thay đổi mà nhiệm vụ cũ vẫn xuất như trước |
| Thẩm quyền | Người kiểm, người duyệt, phạm vi ủy quyền, phiên bản chính sách | Kiểm người duyệt có quyền với đúng chủ và loại nghiệp vụ |
| Kết quả thực hiện | Mã giao dịch đã ghi, lượng trước/sau thực tế, kết quả từng dòng | Phân biệt đã duyệt với đã ghi |
| Phần còn mở | Chủ hồ sơ điều tra, hạn xử lý, điều kiện đóng hoặc xét lại | Không coi sổ khớp là mọi việc đã xong |

Bằng chứng phải gắn đúng phiên bản. Nếu nhân viên sửa đề nghị từ giảm hai thành giảm năm chiếc sau khi được duyệt, phê duyệt cũ không được tự mở rộng cho lượng mới. Tương tự, thay chủ, lô, vị trí, đơn vị hoặc thay chứng cứ then chốt đều cần kiểm lại giá trị của quyết định đã duyệt.

Trong kho nhiều chủ, việc cho người dùng thấy hồ sơ cũng cần đúng phạm vi. Báo cáo gửi khách A chỉ chứa hàng và chênh lệch khách A được phép xem; không đính kèm nguyên phiếu hỗn hợp có tồn và dữ liệu giao dịch của khách B.

## 5. Phân quyền, phê duyệt và cổng thực hiện

Cần tránh để một người vừa tạo chênh lệch, tự kết luận nguyên nhân, tự duyệt và ghi giảm không qua kiểm soát. Mô hình học tập dưới đây phân vai theo công việc; cách tổ chức thực tế có thể khác nhưng phải kiểm được quyền và dấu vết.

| Vai trò | Được quyết định trong phạm vi minh họa | Không tự suy ra |
|---|---|---|
| Người kiểm đếm | Ghi quan sát và điều kiện đếm | Không tự sửa tồn đã ghi |
| Người kiểm lại | Xác minh độc lập phần được yêu cầu | Không tự đóng hồ sơ nguyên nhân chưa rõ |
| Điều phối kho | Xác nhận công việc mở, ràng buộc di chuyển/xuất và kế hoạch xử lý | Không tự chuyển hàng của chủ khác để bù |
| Người duyệt theo chủ hàng | Chấp thuận lượng và lý do trong quyền được giao | Không tự quyết định giá trị hay nghĩa vụ pháp lý ngoài quyền |
| Người thực hiện giao dịch | Ghi đúng đề nghị còn hiệu lực và đối chiếu kết quả | Không đổi số lượng cho tiện khi gặp lỗi |
| Người theo dõi sau ghi | Kiểm báo cáo, lượng giữ và công việc bị ảnh hưởng; theo dõi ngoại lệ | Không xóa bản cũ vì đã có bản thay thế |

Quyền được xét tại mốc quyết định. Một người từng được ủy quyền không có nghĩa mọi phê duyệt sau khi quyền hết hạn đều hợp lệ. Nếu phải thu hồi một phê duyệt đã cấp, hồ sơ cần nêu rõ chưa thực hiện, đã thực hiện hay chưa biết chắc; cách xử lý khác nhau cho mỗi trường hợp.

### 5.1. Các cổng trước khi thực hiện

1. **Đúng hồ sơ còn hiệu lực:** đề nghị không bị thay thế, hủy hoặc đang có quyết định xung đột.
2. **Đúng phạm vi và lượng:** số lượng, dấu, đơn vị, chủ/lô/vị trí trùng với bản được duyệt.
3. **Căn cứ còn phù hợp:** đã tính các giao dịch có căn cứ, chưa có biến động khiến ảnh chụp trước duyệt hết giá trị.
4. **Công việc liên quan được kiểm soát:** nhiệm vụ đã lấy hàng nhưng chưa xuất, lượng giữ hoặc phần đang vận chuyển được xử lý rõ.
5. **Quyền còn hợp lệ:** người duyệt và người thực hiện được phép với loại nghiệp vụ và chủ hàng này.
6. **Chưa ghi cùng tác động:** cùng mã đề nghị/phiên bản chưa được thực hiện thành công trước đó.
7. **Có cách đọc lại kết quả:** nhận được mã giao dịch, lượng sau thực tế và ảnh hưởng từng dòng; lỗi một phần không được báo thành công toàn bộ.

Nếu tồn đã đổi sau khi phê duyệt, không tự đổi lượng điều chỉnh để ép ra “số sau mong muốn”. Ví dụ đã duyệt giảm hai chiếc từ 100 xuống 98, sau đó xuất hợp lệ mười chiếc. Ghi giảm hai ở nền đã phản ánh lần xuất có thể đúng nếu bằng chứng cho thấy phần thiếu vẫn chưa được xử lý và quy trình cho phép; nhưng ép tồn về 98 sẽ tạo tăng giả mười chiếc. Vì vậy phải duyệt **nghiệp vụ và lượng chênh**, không duyệt một con số đích tách khỏi lịch sử.

## 6. Luồng xử lý và các trạng thái cần phân biệt

```mermaid
flowchart TD
    A["Phát hiện chênh lệch đúng phạm vi"] --> B["Giữ mốc đếm và kiểm soát công việc mở"]
    B --> C["Kiểm lại và đối chiếu biến động có căn cứ"]
    C --> D{"Còn chênh chưa giải thích?"}
    D -->|"Không"| E["Hoàn tất nghiệp vụ nguồn và lưu kết luận"]
    D -->|"Có"| F["Lập đề nghị theo lượng và lý do"]
    F --> G["Kiểm chứng cứ, quyền và ảnh hưởng"]
    G --> H{"Đủ điều kiện duyệt?"}
    H -->|"Chưa"| I["Trả bổ sung hoặc từ chối có lý do"]
    I --> F
    H -->|"Đủ"| J["Duyệt đúng phiên bản và phạm vi"]
    J --> K["Kiểm lại điều kiện trước khi ghi"]
    K --> L["Ghi nghiệp vụ một lần và đọc lại kết quả"]
    L --> M["Đối chiếu tồn, lượng giữ và báo cáo"]
    M --> N["Theo dõi nguyên nhân và sửa sai có liên kết"]
```

Nên giữ tối thiểu các kết quả **nháp, chờ xác minh, chờ duyệt, cần bổ sung, bị từ chối, đã duyệt chưa thực hiện, thực hiện chưa rõ kết quả, đã thực hiện và đã được sửa bằng hồ sơ sau**. Không cần buộc mọi doanh nghiệp dùng chính các tên này, nhưng không được gộp những trạng thái có hành động tiếp theo khác nhau.

“Đã thực hiện” của điều chỉnh và “đã đóng” của điều tra là hai mốc độc lập. Hồ sơ có thể đã ghi giảm để số có căn cứ không còn bị phân bổ sai, trong khi việc truy tìm hàng và xác định nguyên nhân vẫn mở. Ngược lại, kết luận không cần điều chỉnh có thể đóng chênh lệch kiểm đếm sau khi chứng minh giao dịch chuyển vị trí, không cần tạo một dòng điều chỉnh bằng không.

Với đề nghị nhiều dòng, quyết định phải nêu cho phép chốt từng dòng hay yêu cầu cả nhóm cùng đạt. Một sửa sai sai đơn vị ở một dòng không cho phép dùng phê duyệt chung để ghi các dòng còn lại nếu chúng phụ thuộc vào cùng phép quy đổi đang bị nghi ngờ.

## 7. Ví dụ hoàn chỉnh: giảm đúng phần thiếu sau khi nhận dữ liệu chuyển vị trí muộn

### 7.1. Dữ kiện và quy tắc đã chốt

Kho W1 giữ hàng của chủ CH-A, sản phẩm vở `NB-A`, lô `L17`, đơn vị **chiếc**. Phạm vi cuộc đếm gồm hai vị trí B1 và B2; khu ST-1 không nằm trong phạm vi đếm này. Các sản phẩm đều là hàng thông thường không nguy hiểm.

Tại 08:00 ngày D0, số ghi nhận có căn cứ là:

| Vị trí | Lượng ghi nhận | Lượng giữ cho đơn | Phần bị chặn chất lượng đã biết |
|---|---:|---:|---:|
| B1 | 60 | 30 | 0 |
| B2 | 40 | 10 | 0 |
| Tổng | 100 | 40 | 0 |

Chính sách giả định:

- Từ 08:55 đến khi chốt kiểm, không cho phát sinh thao tác mới ở B1/B2; công việc chuyển đã xảy ra phải được đối chiếu với mốc 09:00.
- Phần hàng bị phát hiện hỏng nhưng vẫn được kho giữ được chặn cấp dùng, không giảm lượng thực giữ chỉ vì hỏng.
- Chênh thiếu còn lại sau kiểm độc lập có thể được duyệt ghi giảm; mã lý do thể hiện thiếu đã xác minh, nguyên nhân còn điều tra.
- Đề nghị giảm phải có người kiểm lại khác người đếm và người duyệt có quyền với CH-A. Người thực hiện không được đổi phạm vi hoặc lượng sau duyệt.
- Hàng thiếu được xác định ở phần chưa giữ cho đơn. Hai sản phẩm móp bìa cũng thuộc phần chưa giữ; không có giao nhau với 40 chiếc đang giữ cho đơn.
- Giá trị giả định dùng để trình quyền duyệt là 20.000 đồng/chiếc, nên lượng thiếu hai chiếc có cơ sở giá trị minh họa 40.000 đồng. Đây không phải tiền thu hộ, kết luận bồi thường hoặc bút toán kế toán cần áp dụng.

### 7.2. Nhật ký kiểm và các quyết định

| Sự việc hoặc mốc dữ liệu | Bằng chứng và quyết định | Kết quả được phép |
|---|---|---|
| 08:35 D0 | Hai bên xác nhận chuyển 15 chiếc từ B1 sang B2 theo MV-12; thiết bị chưa gửi được | Có sự việc chuyển đã được ghi trên thiết bị; trung tâm chưa được biết để chốt |
| 09:00 | Người đếm xác nhận B1 có 43, B2 có 55; trong 43 ở B1 có hai chiếc móp bìa | Lượng thực thấy 98; hai chiếc móp vẫn nằm trong lượng này |
| 09:15 | Trung tâm chưa nhận được MV-12 | Báo cáo tạm thấy B1 chênh -17, B2 chênh +15, cần đối chiếu; chưa ghi hai điều chỉnh |
| 09:25 | Người khác kiểm lại đúng phạm vi, kết quả 43 và 55 | Xác minh số đếm, không tự giải thích nguyên nhân |
| 10:10 | MV-12 tới trung tâm rồi được gửi lại lần nữa | Chờ kiểm nhận nội dung; bản gửi lại không tạo chuyển 15 lần thứ hai |
| 10:20 | Đối chiếu đúng chủ, lô, vị trí, lượng, thời điểm và xác nhận hai bên; chấp nhận MV-12 | Căn cứ trước đếm được dựng lại B1=45, B2=55; phần chênh còn lại chỉ -2 tại B1 |
| 10:30 | Lập ADJ-21 phiên bản 1: giảm hai chiếc NB-A/L17/CH-A tại B1; hồ sơ tìm hàng vẫn mở | Đề nghị hợp lệ, chưa làm đổi lượng |
| 11:00 | Người có quyền duyệt đúng ADJ-21/v1 và lượng -2 | Đã duyệt chưa ghi |
| 11:02 | Kiểm lại không có biến động xung đột, ghi ADJ-21 thành giao dịch TX-21 và đọc lại | B1=43, B2=55, tổng 98; giảm đúng một lần |
| 11:03 | Máy trạm gửi lại yêu cầu ghi ADJ-21/v1 vì mất phản hồi đầu | Trả kết quả TX-21, tổng vẫn 98 |
| 11:20 | Xuất 10 chiếc đã giữ từ B2 theo PX-31, có xác nhận bàn giao | B2 còn 45, tổng kho 88; lượng giữ giảm từ 40 xuống 30 |

Phép tính phải làm sau khi chấp nhận MV-12:

```text
B1 theo hồ sơ tại 09:00 = 60 - 15 = 45 chiếc
B2 theo hồ sơ tại 09:00 = 40 + 15 = 55 chiếc

B1 chênh chưa giải thích = 43 - 45 = -2 chiếc
B2 chênh chưa giải thích = 55 - 55 = 0 chiếc
Tổng điều chỉnh số lượng cần đề nghị = -2 chiếc
```

Không ghi `-17` ở B1 rồi `+15` ở B2 trước khi xử lý MV-12. Nếu làm vậy, lúc MV-12 được ghi tiếp, số vị trí sẽ sai lại dù tổng kho có thể vẫn trông hợp lý.

### 7.3. Sản phẩm đầu ra: hồ sơ điều chỉnh và bảng tồn sau ghi

Hồ sơ ADJ-21/v1 có thể trình bày gọn như sau:

| Trường | Nội dung đã chốt |
|---|---|
| Phạm vi | CH-A / NB-A / L17 / chiếc / W1 / B1 |
| Mốc đếm | 09:00 D0, phiếu C-21; kiểm độc lập C-21-R lúc 09:25 |
| Căn cứ hồ sơ | 60 tại B1 trừ MV-12 có hiệu lực sự việc 08:35, còn 45 |
| Số kiểm | 43, gồm hai chiếc móp vẫn đang giữ |
| Lượng đề nghị và đã duyệt | -2 chiếc, lượng sau dự kiến tại B1 là 43 khi không có biến động khác |
| Lý do | Thiếu sau kiểm lại và đối chiếu; nguyên nhân chưa xác định |
| Chứng cứ | Hai phiếu đếm, phạm vi kiểm, hồ sơ MV-12, nhật ký công việc mở và kết quả rà vị trí liên quan |
| Lượng giữ và chất lượng | 30 chiếc giữ tại B1 không bị giảm; hai chiếc móp thuộc phần chưa giữ và được chặn riêng |
| Phê duyệt | Người có quyền với CH-A duyệt ADJ-21/v1 lúc 11:00 |
| Kết quả | TX-21 ghi -2 lúc 11:02; đọc lại B1=43/B2=55 |
| Việc chưa xong | Điều tra thiếu hai chiếc; xử lý hai chiếc móp theo hồ sơ chất lượng khác |

Bảng đối chiếu lượng sau các mốc chính:

| Mốc | Tổng đang giữ trong kho | Đạt điều kiện chất lượng | Bị chặn | Đang giữ cho đơn | Khả dụng theo chính sách ví dụ |
|---|---:|---:|---:|---:|---:|
| Sau ADJ-21 lúc 11:02 | 98 | 96 | 2 | 40 | 56 |
| Sau PX-31 lúc 11:20 | 88 | 86 | 2 | 30 | 56 |

Ở đây lượng giữ cho đơn chỉ nằm trong phần đạt và không chồng với lượng bị chặn, nên khả dụng bằng lượng đạt trừ lượng giữ. Nếu doanh nghiệp cho phép giữ trước cả hàng bị chặn thì phải tính giao của hai tập, không dùng máy móc cùng phép trừ này.

Năm điểm phân tích cần rút ra:

1. **Đối chiếu mốc trước khi chọn nghiệp vụ:** 15 chiếc chỉ đổi vị trí; dữ liệu đến muộn giải thích phần lớn sai lệch, không phải một khoản thừa mới.
2. **Lượng và chất lượng là hai chiều:** hai chiếc móp vẫn có mặt trong 98, nên không được vừa chặn hai vừa giảm thêm hai do hỏng.
3. **Nguyên nhân có thể còn mở:** bằng chứng đủ để ghi phần thiếu hai chiếc chưa đủ để quy trách nhiệm hoặc kết luận mất trên chặng nào.
4. **Phê duyệt gắn phiên bản và lượng:** ADJ-21/v1 cho phép -2 ở B1 của CH-A, không cho phép sửa lô hoặc giảm thêm để xử lý một thiếu hụt khác.
5. **Đã ghi phải có kết quả đọc lại:** lần gửi lại chỉ tham chiếu TX-21; việc mất phản hồi không chứng minh lần đầu thất bại.

### 7.4. Nối với kiện, lần giao và COD mà không sửa chéo

Mười chiếc của PX-31 thuộc đơn DH-31, được đóng thành K-31A chứa sáu chiếc và K-31B chứa bốn chiếc, cùng vận đơn VD-31. Dịch vụ giả định cho phép giao tách theo kiện, COD 100.000 đồng/chiếc; phí vận chuyển thanh toán riêng.

- Lần giao LG-31-01 giao K-31A, có POD hợp lệ và thu 600.000 đồng. K-31B chưa được người nhận chấp nhận nên chưa thu 400.000 đồng của phần này.
- LG-31-02 tiếp tục không giao được K-31B. Chủ hàng duyệt hoàn đúng kiện; việc duyệt hoàn chưa làm bốn chiếc quay lại tồn kho.
- Ngày D1, kho ký nhận hoàn đủ bốn chiếc nhưng chờ kiểm chất lượng. Khi đó tổng kho tăng từ 88 lên 92; lượng đạt vẫn 86, lượng bị chặn là sáu gồm hai móp cũ và bốn chờ kiểm hoàn. Lượng giữ cho đơn còn 30, khả dụng vẫn 56.
- Người thu nộp 590.000 đồng, quỹ xác nhận đúng số đó. Thực thu đã xác minh 600.000, chênh nộp 10.000 còn mở; 400.000 chưa thu không được cộng vào thiếu nộp.

Kết quả toàn phạm vi nguồn có thể đối chiếu: **100 chiếc ban đầu = 92 chiếc kho đang giữ + sáu chiếc đã giao người nhận + hai chiếc đã ghi thiếu**. Hai chiếc thiếu không được mô tả như vật thể đang ở một vị trí xác định. COD thiếu nộp 10.000 không phải lý do tăng/giảm tồn NB-A để làm báo cáo tiền cân bằng.

### 7.5. Nhánh biên độc lập: tìm lại hàng sau khi đã ghi giảm

Xét nhánh khác, tại 12:00 D0 sau lần xuất PX-31 nhưng chưa phát sinh nhận hoàn D1, phát hiện hai chiếc tại ST-1. Kiểm xác minh đúng CH-A/NB-A/L17 và liên kết được với phần đã ghi giảm ADJ-21. ST-1 nằm ngoài phạm vi cuộc đếm ban đầu; việc tìm lại lúc 12:00 không tự chứng minh hai chiếc đã nằm ở đó lúc 09:00.

Chính sách của nhánh này cho phép lập đề nghị tăng tìm lại **+2 tại ST-1**, liên kết ADJ-21/TX-21 và bằng chứng mới; hai chiếc tiếp tục chờ kiểm trước cấp dùng. Sau duyệt và ghi một lần, tổng kho từ 88 lên 90. Không đồng thời đảo ADJ-21 thêm +2 tại B1, vì sẽ khôi phục cùng phần hàng hai lần. Nếu doanh nghiệp chọn cơ chế đảo và ghi lại thay vì tăng tìm lại thì phải thiết kế một bộ sửa sai tương đương, có liên kết và kiểm tổng, không kết hợp hai cách.

Đây là nhánh thay thế để phân tích, không cộng thêm vào số 92 sau nhận hoàn của luồng chính. Báo cáo 09:15 vẫn giữ trạng thái thiếu đang xác minh; báo cáo tại 11:05 vẫn ghi đã giảm theo căn cứ khi đó; báo cáo sau tìm lại cho biết quyết định mới và ảnh hưởng mới, không xóa lịch sử trước.

## 8. Ghi một lần, xử lý lỗi và sửa sai sau thực hiện

Mất phản hồi và thực hiện một phần đòi hỏi hành động khác nhau theo điều đã xác minh:

| Điểm gián đoạn | Điều đã biết | Hành động an toàn |
|---|---|---|
| Gửi đề nghị duyệt nhưng chưa có phản hồi | Chưa biết người duyệt có nhận hay chưa | Tra đúng mã đề nghị/phiên bản, không lập hồ sơ khác chỉ vì chờ lâu |
| Người duyệt đã duyệt, máy ghi giao dịch chưa gửi | Có quyền, chưa có bằng chứng thực hiện | Kiểm hiệu lực và nền tồn trước khi tiếp tục |
| Gửi lệnh thực hiện nhưng mất phản hồi | Chưa biết tác động đã ghi hay chưa | Tra kết quả cùng mã nghiệp vụ; giữ trạng thái chưa rõ, không ghi lại bằng mã mới |
| Một nhóm nhiều dòng có một số dòng thành công | Biết kết quả từng dòng, nhóm chưa hoàn tất | Giữ mã kết quả dòng đã ghi, xử lý phần còn lại theo chính sách đã chốt |

Nếu một đề nghị giảm sai đã thực hiện, không sửa trực tiếp số lượng của giao dịch cũ thành số đúng rồi mất dấu trước/sau. Hồ sơ sửa cần chỉ rõ giao dịch bị tác động, lý do kết luận lại, phạm vi bù, người duyệt và các báo cáo/công việc cần cập nhật. Một phê duyệt bị rút sau khi thực hiện không làm giao dịch tự biến mất; cần quyết định sửa sai theo trạng thái thực tế.

Lỗi lô hoặc chủ có thể giữ nguyên tổng nhưng làm sai nguồn cấp và quyền xuất. Do đó cổng đọc lại phải kiểm từng chiều tồn, không chỉ kiểm tổng nhà kho. Với đơn đang giữ hàng, nếu lượng được duyệt giảm thực sự giao với lượng đã giữ, phải có phương án giảm giữ hoặc cấp thay có thẩm quyền; không âm thầm để nhiệm vụ lấy hàng tiếp tục dùng nguồn không đủ.

Khi chia sẻ sự kiện với đối tác, một sự kiện sửa sai cũng phải giữ được liên hệ với khẳng định cũ và mốc tiếp nhận. GS1 EPCIS có khái niệm khai báo sai và sự kiện sửa liên quan; đó là nguồn tham khảo cho truy vết, không phải sự phê duyệt điều chỉnh tồn hay thay thế quy trình kho trong bài.

## 9. Quy tắc nghiệm thu có thể kiểm bằng dữ kiện

| Mã | Tình huống | Kết quả cần quan sát |
|---|---|---|
| AC-01 | Hai vị trí chênh -17/+15, có chuyển 15 trước mốc đếm tới muộn và được xác minh | Xử lý nghiệp vụ chuyển, đề nghị còn -2; không tạo hai điều chỉnh độc lập trước khi đối chiếu |
| AC-02 | Hai chiếc móp vẫn thuộc số đếm | Lượng thực giữ không giảm do việc chặn chất lượng; hồ sơ chặn riêng đúng hai chiếc |
| AC-03 | Người lập sửa -2 thành -5 sau duyệt | Phiên bản mới không được dùng quyết định duyệt cũ để ghi |
| AC-04 | Người chỉ được duyệt cho CH-A nhận đề nghị CH-B | Không được phê duyệt ngoài phạm vi; có kết quả và dấu vết từ chối hoặc chuyển đúng người |
| AC-05 | Gửi lại ADJ-21/v1 sau TX-21 thành công | Trả cùng kết quả, tổng sau vẫn 98 trước lần xuất PX-31 |
| AC-06 | Nền tồn đổi bởi một lần xuất hợp lệ sau duyệt | Không ép về số sau cũ; kiểm lại lượng chênh và phần hàng bị tác động trước khi tiếp tục |
| AC-07 | Quyền thực hiện bị thu hồi trước lúc ghi | Chặn ghi mới theo quyền; không tự xóa các giao dịch hợp lệ đã ghi trước đó |
| AC-08 | Nhận biết kết quả một phần trong nhóm dòng | Chỉ dòng thành công có tác động; báo rõ dòng chờ/lỗi và không áp lại dòng đã thành công |
| AC-09 | Phần thiếu được tìm lại sau khi đã giảm | Đề nghị mới liên kết giao dịch cũ; tổng khôi phục đúng phần tìm lại một lần và giữ trạng thái kiểm |
| AC-10 | Chủ hàng chỉ được xem hồ sơ của mình | Báo cáo không lộ dữ liệu của chủ khác trong phiếu kiểm hỗn hợp |
| AC-11 | POD tới muộn hoặc tiền nộp thiếu | Xử lý bằng chứng giao/đối soát riêng; không tạo điều chỉnh tồn không có căn cứ vật lý |
| AC-12 | Đã ghi giảm nhưng nguyên nhân còn điều tra | Tồn phản ánh giao dịch đã ghi; hồ sơ nguyên nhân vẫn có người xử lý và điều kiện đóng riêng |

Các quy tắc trên kiểm chất lượng yêu cầu nghiệp vụ, không khẳng định một hệ thống có sẵn tự hỗ trợ đầy đủ. Khi áp dụng vào phần mềm cụ thể phải đối chiếu giới hạn quy trình, loại nhật ký và khả năng đọc lại thực tế; không gắn tên một tính năng phê duyệt rồi giả định mọi luồng kho đều đi qua nó.

## Lỗi thường gặp và cách sửa

| Cách làm sai | Hệ quả vận hành | Cách sửa cụ thể |
|---|---|---|
| Ghi đè tồn hiện tại bằng số đếm cũ | Xóa tác động của lần xuất/nhập hợp lệ sau mốc đếm | Giữ mốc đếm, đối chiếu cầu nối và duyệt lượng nghiệp vụ, không chỉ số đích |
| Bù thừa thiếu giữa vị trí, lô hoặc chủ | Tổng khớp nhưng sai nguồn cấp, truy vết và quyền xuất | Đối chiếu từng chiều; dùng nghiệp vụ chuyển có căn cứ nếu đúng là đổi vị trí |
| Dùng lý do “mất cắp” khi mới kiểm thiếu | Hồ sơ mang kết luận không được chứng minh | Ghi thiếu đã xác minh, giữ nguyên nhân đang điều tra và đầu mối xử lý |
| Coi hàng hỏng là hàng không còn giữ | Vừa mất dấu vật thể vừa dễ giảm lượng hai lần | Chặn chất lượng đúng phần lượng; chỉ giảm khi có nghiệp vụ khác và bằng chứng phù hợp |
| Tự duyệt hoặc dùng quyền không đúng chủ | Không có kiểm soát độc lập, khó xác định quyết định hợp lệ | Chốt ma trận quyền theo loại/phạm vi, lưu người kiểm và người duyệt |
| Gửi lại bằng mã mới sau mất phản hồi | Một chênh lệch bị ghi hai lần | Tra cứu cùng đề nghị/phiên bản, giữ kết quả chưa rõ và đọc lại trước khi ghi tiếp |
| Sửa đề nghị đã duyệt nhưng giữ dấu duyệt cũ | Lượng thực ghi khác lượng được cho phép | Tạo phiên bản mới và đánh giá lại phạm vi phê duyệt |
| Dùng điều chỉnh kho để làm COD cân | Tồn vật lý và nghĩa vụ tiền đều bị sai | Giữ giao dịch thu/nộp/POD riêng; mở chênh tiền có chủ xử lý, không sửa hàng để bù |

## Bài thực hành

Các bài dưới đây độc lập với nhau và độc lập với ví dụ chính. Dữ liệu trong từng bài là dữ liệu giả định đã đủ để lập kết luận trong phạm vi yêu cầu; không cộng các lượng hoặc khoản tiền giữa các bài.

### Bài 1 — Chuyển vị trí hay điều chỉnh thừa thiếu?

Tại 08:00, khách A có 80 hộp HB ở P1 và 20 ở P2, cùng lô L2 và đơn vị hộp. Lần đếm 09:00 xác nhận P1=64, P2=35. Một hồ sơ chuyển 15 hộp P1 sang P2 có sự việc 08:30, xác nhận hai bên, tải lên 10:00 và được kiểm nhận 10:10. Người kiểm lại lúc 09:20 đếm cùng kết quả; không có giao dịch khác tới mốc 09:00.

Yêu cầu: lập bảng lượng hồ sơ đã đối chiếu, lượng đếm và chênh từng vị trí; xác định loại nghiệp vụ cần xử lý, lượng điều chỉnh còn phải đề nghị và nội dung lý do khi chưa biết nguyên nhân. Nêu điều báo cáo theo dữ liệu biết tới 09:15 được phép kết luận.

### Bài 2 — Đã duyệt nhưng nền tồn và hàng bị chặn thay đổi

Hồ sơ kiểm xác minh thiếu ba chiếc của khách A tại kho K, không giao với lượng giữ. Khi lập đề nghị, tồn ghi nhận là 50, trong đó giữ cho đơn 20; không có hàng bị chặn. Đề nghị v1 giảm ba được duyệt. Trước khi thực hiện, một phiếu xuất hợp lệ lấy mười chiếc từ lượng giữ đã ghi thành công. Đồng thời kiểm chất lượng mới chặn hai chiếc không thuộc lượng giữ còn lại, hai chiếc đó vẫn ở kho. Mọi bằng chứng thiếu ba vẫn còn hiệu lực; chính sách cho phép ghi lượng chênh đã duyệt sau khi kiểm lại các thay đổi này.

Yêu cầu: tính lượng tồn, lượng giữ, lượng bị chặn và khả dụng sau từng bước; chỉ ra vì sao không được đặt tồn về 47 hoặc giảm thêm hai vì chặn chất lượng. Nêu những gì phải đọc lại khi giao dịch giảm được ghi.

### Bài 3 — Mất phản hồi, tìm lại và phần tiền không khớp

ADJ-8/v1 đã được duyệt giảm hai sản phẩm. Máy trạm gửi thực hiện lúc 11:00 nhưng mất phản hồi. Lúc 11:05 tra cứu trả TX-8 đã thành công, tồn của phạm vi là 28. Không có biến động tiếp theo trước 12:00. Tại 12:00 tìm lại đúng hai sản phẩm tại khu chờ S, đủ bằng chứng liên hệ với ADJ-8; chất lượng chưa được chấp nhận. Chính sách cho phép đề nghị tăng tìm lại tại S thay vì đồng thời đảo giảm cũ. Một vận đơn khác có thực thu COD được xác minh 400.000 đồng, quỹ nhận 390.000 đồng.

Yêu cầu: lập bảng trạng thái và hành động tại 11:00, 11:05, 12:00 và sau khi đề nghị tìm lại được duyệt/ghi; tính tồn sau tìm lại, nói rõ phần nào được cấp dùng và khoản chênh tiền nào còn mở. Nêu ba liên kết chứng cứ phải có để tránh khôi phục cùng hai sản phẩm hai lần.

### Bài 4 — Đề nghị nhiều dòng, bằng chứng mới và sửa sai một phần

Khách A có cùng sản phẩm X, đơn vị chiếc, tại kho K: lô L5 ở P1 ghi nhận 40; lô L6 ở P2 ghi nhận 30 và P3 ghi nhận 0. Hai lô không có lượng ghi nhận ở vị trí khác, kể cả S. Đếm lúc 09:00 tại P1/P2 lần lượt thấy L5=38 và L6=29, kiểm lại không đổi. P3 không thuộc phạm vi đếm. ADJ-40/v1 được duyệt gồm dòng 1 giảm hai L5 tại P1 và dòng 2 giảm một L6 tại P2. Chính sách cho phép thực hiện từng dòng độc lập sau khi kiểm lại điều kiện của chính dòng đó.

Lúc 10:00, dòng 1 ghi thành TX-40-1 nhưng phản hồi chung bị mất. Lúc 10:05, tra cứu xác nhận dòng 1 thành công và dòng 2 chưa ghi, đang bị chặn để xác minh. Cùng lúc, hồ sơ MV-40 được kiểm nhận: đã chuyển một chiếc L6 từ P2 sang P3 lúc 08:40, có xác nhận hai bên và kiểm đúng một chiếc ở P3; đây là chuyển có căn cứ giải thích trọn chênh L6. Sau đó nghiệp vụ chuyển được ghi đúng một lần và người có quyền hủy phần chưa thực hiện của ADJ-40/v1, không xóa kết quả dòng 1. Lúc 10:20, xuất hợp lệ năm chiếc L5 từ P1. Lúc 11:00, tìm lại một chiếc L5 tại S, chứng minh thuộc phần đã giảm ở dòng 1; đề nghị tăng tìm lại một chiếc tại S được duyệt và ghi một lần, hàng này vẫn chờ kiểm chất lượng. Không có biến động khác; không đồng thời đảo dòng 1.

Yêu cầu: lập bảng quyết định cho từng dòng ADJ-40, bảng tồn cuối theo lô/vị trí và kiểm tổng bằng các biến động. Viết ba tiêu chí nghiệm thu bao phủ gửi lại nhóm, bằng chứng chuyển tới muộn và khôi phục phần tìm lại. Nêu vì sao thu hồi phần duyệt chưa thực hiện không làm TX-40-1 biến mất.

<details>
<summary>Đáp án gợi ý cho Bài 1–4</summary>

#### Đáp án Bài 1

| Phạm vi tại mốc 09:00 | Hồ sơ sau đối chiếu chuyển | Đếm thực tế | Chênh chưa giải thích |
|---|---:|---:|---:|
| A / HB / L2 / P1 / hộp | 80 − 15 = 65 | 64 | -1 |
| A / HB / L2 / P2 / hộp | 20 + 15 = 35 | 35 | 0 |
| Tổng | 100 | 99 | -1 |

Hoàn tất nghiệp vụ chuyển 15 hộp có căn cứ trước khi đề nghị giảm một hộp ở P1. Lý do phù hợp là “thiếu một hộp sau kiểm lại và đối chiếu, nguyên nhân chưa xác định”, không phải kết luận mất cắp. Chuyển vị trí không làm đổi tổng 100, nên không thể giải thích phần thiếu một hộp còn lại.

Báo cáo theo dữ liệu biết tới 09:15 chỉ có thể ghi chênh tạm P1=-16 và P2=+15 đang cần đối chiếu; chưa có căn cứ dữ liệu trung tâm để coi chuyển đã được kiểm nhận. Sau 10:10 có thể lập kết luận hồi cứu theo mốc 09:00, kèm hồ sơ chuyển và mốc chấp nhận mới. Không sửa lặng báo cáo cũ thành báo cáo vốn đã biết dữ kiện muộn.

#### Đáp án Bài 2

| Sau bước | Tồn ghi nhận | Giữ cho đơn | Bị chặn | Khả dụng |
|---|---:|---:|---:|---:|
| Lập đề nghị, chưa ghi giảm | 50 | 20 | 0 | 30 |
| Xuất mười từ lượng giữ | 40 | 10 | 0 | 30 |
| Chặn chất lượng hai chiếc không giao lượng giữ | 40 | 10 | 2 | 28 |
| Ghi lượng chênh đã duyệt -3 | 37 | 10 | 2 | 25 |

Khả dụng ở đây bằng tồn trừ giữ trừ chặn vì các tập không giao nhau; ba chiếc thiếu cũng không thuộc lượng giữ hay hai chiếc bị chặn. Đặt tồn về 47 sẽ bỏ tác động của lần xuất mười; giảm thêm hai do chất lượng lại ghi mất hàng vẫn đang ở kho. Trước khi thực hiện phải kiểm bằng chứng thiếu vẫn còn hiệu lực và chính sách cho phép áp -3 trên nền mới, không tự suy từ dấu duyệt cũ.

Đọc lại đúng mã đề nghị/v1, mã giao dịch thành công, lượng -3 đúng chủ/phạm vi/đơn vị, nền trước 40 và sau 37, giữ 10, chặn 2, khả dụng 25. Kiểm lần gửi lại trả cùng kết quả, không có tác động -3 thứ hai, và nhiệm vụ lấy hàng không tiếp tục dùng lượng đã thiếu.

#### Đáp án Bài 3

| Mốc | Trạng thái, hành động | Lượng có thể kết luận |
|---|---|---|
| 11:00 | Thực hiện chưa rõ kết quả; giữ ADJ-8/v1 và tra cùng mã, không lập mã mới để giảm lại | Chưa được khẳng định giao dịch thất bại hoặc thành công chỉ từ mất phản hồi |
| 11:05 | TX-8 xác nhận thành công; gắn kết quả vào đề nghị, không phát lại tác động | Tồn ghi nhận 28 |
| 12:00 khi tìm thấy | Ghi bằng chứng vật lý hai chiếc ở S và lập đề nghị tăng tìm lại, chờ duyệt/ghi | Tồn ghi nhận vẫn 28; việc tìm thấy chưa tự ghi +2 |
| Sau duyệt và ghi tìm lại một lần | Liên kết giao dịch mới với ADJ-8/TX-8; chặn cấp dùng hai chiếc chờ kiểm | Tồn ghi nhận 30; hai chiếc tìm lại chưa khả dụng |

Không đủ dữ kiện về lượng giữ hoặc phần chặn khác để kết luận toàn bộ 28 chiếc còn lại đều cấp được. Tiền thiếu nộp là 400.000 − 390.000 = 10.000 đồng, mở hồ sơ đối soát COD riêng; không đổi số sản phẩm để cân tiền.

Ba nhóm liên kết cần có: (1) đề nghị ADJ-8/v1 và TX-8 chứng minh đã giảm đúng hai chiếc; (2) phiếu tìm lại ghi danh tính, lượng, vị trí S, thời điểm và bằng chứng liên hệ phần thiếu; (3) đề nghị tăng mới, phê duyệt và giao dịch đã ghi, có kiểm rằng cùng phần hàng chưa được khôi phục bằng đảo giảm hoặc giao dịch tìm lại khác. Nhóm thứ ba giúp ngăn cả gửi trùng lẫn hai cơ chế khôi phục đồng thời.

#### Đáp án Bài 4

| Dòng | Kết quả tra cứu và quyết định | Tác động được giữ |
|---|---|---|
| 1: L5/P1, -2 | Đã thành công TX-40-1; đọc lại kết quả, không thực hiện lại khi gửi lại nhóm | 40 → 38 tại P1; tìm lại sau đó là hồ sơ mới, không sửa TX-40-1 |
| 2: L6/P2, -1 | Chưa ghi; MV-40 giải thích chênh nên dừng và hủy phần chưa thực hiện có thẩm quyền | Không ghi -1; chuyển một chiếc P2 → P3 đúng một lần |

| Phạm vi cuối | Phép tính | Lượng |
|---|---|---:|
| L5 / P1 | 40 − 2 − 5 | 33 |
| L5 / S | 0 + 1 tìm lại | 1, chờ kiểm |
| Tổng L5 | 33 + 1 | 34 |
| L6 / P2 | 30 − 1 chuyển | 29 |
| L6 / P3 | 0 + 1 chuyển | 1 |
| Tổng L6 | 29 + 1 | 30 |
| Tổng hai lô | 70 − 2 − 5 + 1 | 64 |

Chuyển MV-40 không làm đổi tổng L6; không bù chênh hai lô cho nhau. Một trong hai chiếc đã giảm của L5 được tìm lại, nên chỉ tăng một; chiếc còn thiếu vẫn thuộc hồ sơ điều tra. Chưa đủ dữ kiện lượng giữ để tính khả dụng toàn kho, riêng một chiếc ở S chắc chắn chưa được cấp dùng.

Ba tiêu chí nghiệm thu mẫu:

1. **Cho trước** TX-40-1 thành công và dòng 2 chưa ghi, **khi** gửi lại ADJ-40/v1, **thì** trả lại kết quả dòng 1, giữ dòng 2 bị chặn/hủy và không giảm thêm ở bất kỳ dòng nào.
2. **Cho trước** MV-40 đã được kiểm nhận với sự việc trước mốc đếm, **khi** chốt phần L6, **thì** P2=29/P3=1, tổng L6=30 và không phát sinh giảm thiếu một chiếc.
3. **Cho trước** đã giảm hai L5 và chỉ tìm lại một tại S, **khi** đề nghị tăng tìm lại được duyệt/ghi rồi gửi lại, **thì** chỉ tăng một lần, tổng hai lô vẫn 64 sau lần gửi lại, một ở S vẫn chờ kiểm và không có đảo giảm +2 kèm theo.

Thu hồi phần duyệt chưa thực hiện chỉ ngăn dòng 2 được ghi; TX-40-1 đã tác động tồn thật nên vẫn phải có trong lịch sử. Nếu sau này kết luận dòng 1 sai thì cần hồ sơ sửa có bằng chứng và thẩm quyền, không dùng việc hủy phần còn lại để xóa kết quả đã ghi.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao lý do “thiếu sau kiểm lại, nguyên nhân đang điều tra” có thể đủ để đề nghị điều chỉnh mà chưa đủ để quy trách nhiệm?
2. Đếm một sê ri mười lần có chứng minh tồn mười sản phẩm không? Phải đối chiếu đối tượng nào?
3. Phê duyệt giảm hai chiếc có còn cho phép ghi nếu người lập sửa thành giảm năm hoặc đổi chủ hàng? Vì sao?
4. Tại sao một kiện vẫn ở kho nhưng bị chặn chất lượng khác với một kiện đã rời kho theo phiếu xuất hợp lệ?
5. Khi nào hai báo cáo cùng mô tả mốc đếm 09:00 có thể khác nhau mà không mâu thuẫn? Cần giữ dữ liệu gì để giải thích?
6. POD tới muộn, thiếu tiền nộp COD và tìm lại hàng sau điều chỉnh giảm có thể dùng chung một giao dịch tăng tồn không? Vì sao?

<details>
<summary>Đáp án gợi ý cho câu hỏi tự kiểm tra 1–6</summary>

1. Kiểm lại và đối chiếu có thể chứng minh lượng hồ sơ không còn phù hợp trong một phạm vi, nên người có quyền có thể duyệt giảm theo chính sách. Chúng chưa chứng minh ai gây thiếu hoặc nghĩa vụ bồi thường; hồ sơ nguyên nhân cần chứng cứ và quyết định riêng, có thể vẫn mở sau khi ghi tồn.
2. Không. Phải đối chiếu tập cá thể có định danh khác nhau, điều kiện quan sát và phạm vi kiểm, không lấy số lượt quét làm lượng hàng. Quét lặp cùng sê ri chỉ xác nhận lại cùng nhận diện; nhãn trùng trên hai vật thể cần xử lý xung đột nhận diện.
3. Không dùng dấu duyệt cũ cho phần thay đổi. Lượng, chủ và bằng chứng gắn với một phiên bản được duyệt; sửa chúng có thể đổi cả tác động và người có quyền. Cần phiên bản mới và đánh giá/phê duyệt lại phần liên quan trước khi ghi.
4. Chặn chất lượng thay đổi quyền cấp dùng trong khi vật thể vẫn thuộc lượng kho đang giữ. Xuất hợp lệ làm giảm lượng kho giữ theo bằng chứng bàn giao. Nhầm hai việc dễ vừa chặn vừa giảm cùng lượng hoặc làm mất dấu hàng chờ xử lý.
5. Có thể một báo cáo chỉ dùng dữ liệu biết tới 09:15, còn báo cáo hồi cứu dùng hồ sơ chuyển xảy ra trước 09:00 nhưng được nhận và kiểm sau đó. Giữ mốc sự việc, mốc nhận, mốc kiểm nhận, mốc chốt dữ liệu, căn cứ và phiên bản báo cáo; không ghi đè bản cũ để che khác biệt.
6. Không. POD cập nhật bằng chứng kết quả của đúng lần giao/kiện; thiếu nộp COD thuộc đối soát thực thu với thực nộp; tìm lại sau giảm mới là căn cứ xem xét nghiệp vụ tăng đúng phần hàng, sau duyệt và ghi một lần. Không sự kiện nào tự thay thế bằng chứng hoặc quyền của hai loại còn lại.

</details>

## Checklist nghiệm thu

- [ ] Chỉ ra đúng chủ hàng, sản phẩm, lô/cá thể, đơn vị, kho, vị trí và trạng thái của từng dòng điều chỉnh.
- [ ] Tái tính được chênh tại cùng mốc đếm sau khi đối chiếu các giao dịch nguồn có căn cứ, kể cả bản tin tới muộn.
- [ ] Phân biệt lượt quét với tập cá thể và không cộng lại tác động của sự kiện gửi trùng.
- [ ] Lưu số đếm, kiểm lại độc lập, điều kiện đếm và phần công việc mở đủ để người khác kiểm lại lượng đề nghị.
- [ ] Lý do nêu đúng điều đã chứng minh; nguyên nhân, trách nhiệm chưa rõ có hồ sơ và người theo dõi riêng.
- [ ] Quyền duyệt và thực hiện khớp chủ hàng/loại nghiệp vụ; thay lượng hoặc phạm vi không dùng quyết định của phiên bản cũ.
- [ ] Kiểm lại nền tồn, lượng giữ, hàng bị chặn và nhiệm vụ lấy hàng trước khi ghi, không ép về số đích cũ.
- [ ] Tra được kết quả từng dòng bằng cùng mã đề nghị/phiên bản; mất phản hồi hoặc thành công một phần không gây ghi lặp.
- [ ] Hồ sơ tìm lại/sửa sai liên kết giao dịch gốc, tăng đúng phần tìm thấy một lần và giữ điều kiện kiểm chất lượng.
- [ ] Đọc lại lượng trước/sau từng chiều; tách tác động tồn khỏi POD, từng lần giao và chênh COD, giữ các phiên bản báo cáo có mốc dữ liệu.

## 10. Ghi nhớ khi thiết kế yêu cầu điều chỉnh

Một quy trình điều chỉnh có thể kiểm được phải cho phép lần theo **phạm vi hàng → mốc đếm → giao dịch đã đối chiếu → phần chênh còn lại → lý do và chứng cứ → đúng người duyệt → giao dịch đã thực hiện → ảnh hưởng và việc còn mở**. Mỗi mũi nối cần dữ liệu hoặc bằng chứng, không chỉ một ghi chú “đã xử lý”.

Mục đích không phải ngăn mọi thay đổi số tồn, mà là bảo đảm thay đổi nào cũng giải thích được và không tạo nghĩa vụ hàng hoặc tiền giả. Lượng sổ đã khớp là một kết quả cần thiết trong phạm vi đã kiểm; nó không tự chứng minh hàng đã được giao đủ, nguyên nhân đã được điều tra xong, hay COD đã nộp đủ.

## Tài liệu tham khảo

1. [Microsoft Learn — Reason codes for inventory counting](https://learn.microsoft.com/en-us/dynamics365/supply-chain/warehousing/reason-codes-for-counting-journals): tra cách tổ chức mã lý do và chính sách bắt buộc/tùy chọn cho kiểm đếm, phục vụ phân tích dữ liệu chênh lệch. Danh mục và quyền trong bài là mô hình riêng.
2. [Microsoft Learn — Inventory journal approval workflows](https://learn.microsoft.com/en-us/dynamics365/supply-chain/inventory/inventory-journal-workflow): đối chiếu phê duyệt nhật ký và phạm vi hỗ trợ được tài liệu nêu; không suy rằng một workflow bao phủ mọi nghiệp vụ do Warehouse Management tạo.
3. [Microsoft Learn — Inventory journals](https://learn.microsoft.com/en-us/dynamics365/supply-chain/inventory/inventory-journals): tra sự khác biệt giữa các loại nhật ký như điều chỉnh, chuyển và kiểm đếm; dùng để tránh chọn một loại giao dịch chỉ vì muốn đổi con số.
4. [GS1 — EPCIS and CBV Linked Data Model: ObjectEvent](https://ref.gs1.org/epcis/ObjectEvent): tra lớp sự kiện, thời điểm ghi nhận, thông tin truy vết và liên hệ khai báo sai; không dùng một bản ghi sự kiện thay cho phê duyệt điều chỉnh kho.
