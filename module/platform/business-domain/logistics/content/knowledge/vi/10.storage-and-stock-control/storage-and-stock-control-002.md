# Đưa hàng vào vị trí theo kích thước, tần suất lấy và điều kiện bảo quản

> Vị trí gần cửa xuất nhất không phải lúc nào cũng là vị trí được phép đặt hàng. Trước khi tối ưu quãng đường lấy, phải chứng minh đúng đơn vị hàng có thể đặt vào vị trí, không vượt sức chứa đã cam kết và đáp ứng điều kiện bảo quản; một đề xuất vị trí chưa chứng minh hàng đã được đưa tới đó.

## Mục tiêu học tập

- Phân biệt đơn vị hàng được đặt, lượng sản phẩm bên trong, nhiệm vụ đưa vào vị trí và bằng chứng nhận giữ tại đích.
- Lập bảng điều kiện bắt buộc về hình học, sức chứa, bảo quản và chính sách trộn trước khi xếp ưu tiên theo tần suất lấy.
- Tính phần sức chứa có thể cấp thêm mà không đếm trùng giữ chỗ với thực chiếm hoặc tự giải phóng chỗ khi chỉ lấy bớt sản phẩm.
- Xác định kết quả và chủ xử lý khi đường đi hoặc điều kiện vị trí thay đổi trong lúc nhiệm vụ đang thực hiện ngoại tuyến.
- Thiết kế tiêu chí nghiệm thu nối đúng sự kiện di chuyển, vị trí, phần hàng xuất, POD và COD mà không sao chép trạng thái giữa các đối tượng.

Bài học tập trung vào quyết định nghiệp vụ đưa hàng vào vị trí sau tiếp nhận hoặc sau một lần di chuyển nội bộ. Các mã, giới hạn sức chứa, tần suất và số tiền trong tình huống đều là dữ liệu giả định của kho học tập. Đây không phải hướng dẫn thiết kế kết cấu kệ, định mức an toàn, điều kiện bảo quản cho mọi sản phẩm hay cấu hình bắt buộc của một phần mềm quản lý kho.

## 1. Xác định đang đưa đối tượng nào vào vị trí

“Đã nhập kho” có thể đang nói về bốn việc khác nhau: kho đã nhận giữ, số lượng đã được kiểm, hàng đã được chấp nhận sử dụng, hoặc hàng đã được đặt vào một vị trí cụ thể. Chúng có thể xảy ra ở các mốc khác nhau. Một thùng ở khu chờ kiểm vẫn cần người giữ và vị trí quan sát được, nhưng chưa được coi là hàng có thể lấy để thực hiện đơn.

Trước khi chọn chỗ, cần phân biệt các đối tượng sau:

| Đối tượng | Vai trò trong quyết định vị trí | Không được dùng thay cho |
|---|---|---|
| Dòng sản phẩm theo chủ hàng, mã hàng, lô, đơn vị tính | Xác định phần hàng có đặc tính và yêu cầu giống nhau | Danh tính của từng thùng hoặc pallet đang di chuyển |
| Đơn vị hàng được đặt | Thùng, pallet hoặc phần hàng được phép vận chuyển và đặt như một đơn vị | Toàn bộ lượng trên thông báo hàng đến |
| Vị trí | Điểm đích được định danh và có hồ sơ sức chứa/điều kiện | Tên khu vực chung như “kho khô” |
| Nhiệm vụ đưa vào vị trí | Phạm vi hàng, nguồn, đích, người thực hiện và điều kiện hoàn tất | Bằng chứng hàng đã nằm ở đích |
| Đơn hàng | Nhu cầu thương mại mà tồn kho có thể được cấp cho sau này | Kiện đầu vào hoặc số lần di chuyển nội bộ |
| Kiện giao, vận đơn và lần giao | Đối tượng của luồng xuất, vận chuyển và giao nhận | Vị trí hoặc nhiệm vụ đưa hàng vào kệ |

Một thùng chứa hai mã hàng cần hồ sơ thành phần đủ rõ nếu chính sách cho phép đưa nguyên thùng vào vị trí. Không được suy rằng mọi sản phẩm trong thùng có chung yêu cầu bảo quản chỉ vì chúng cùng đi trên một vận đơn. Tương tự, không tách một pallet thành nhiều phần bằng cách sửa số lượng trên màn hình khi chưa có thao tác tách được chấp thuận và đối chiếu hàng.

Người phân tích cần chốt **cấp đơn vị được đặt** trước khi tính sức chứa. Nếu vị trí được giới hạn theo số pallet, phải biết hàng đang chiếm bao nhiêu chỗ pallet; nếu giới hạn theo thùng, phải biết quy cách thùng áp dụng. Không dùng “20 món” để thay cho “một thùng” khi tính số chỗ.

## 2. Lọc điều kiện bắt buộc trước, chọn ưu tiên sau

Quyết định nên có hai tầng rõ ràng:

1. **Tập vị trí đủ điều kiện:** đáp ứng mọi ràng buộc bắt buộc cho đúng đơn vị hàng và thời điểm thực hiện.
2. **Thứ tự ưu tiên trong tập đó:** lựa chọn theo tần suất lấy, đường đi, nhu cầu bổ sung, mức tập trung hàng và chi phí thao tác.

Nếu không còn vị trí đủ điều kiện, kết quả đúng là “chưa có phương án được chấp nhận”, kèm nơi đang giữ hàng và người xử lý. Không chọn vị trí gần nhất rồi dùng một ghi chú để bỏ qua điều kiện bắt buộc.

| Nhóm kiểm | Câu hỏi nghiệp vụ cần trả lời | Ví dụ kết quả không đạt |
|---|---|---|
| Danh tính và trạng thái hàng | Đúng chủ hàng, mã, lô, đơn vị đặt? Đã được phép đi tiếp chưa? | Thùng chờ kiểm chưa được cấp cho nhiệm vụ lưu thường |
| Hình học và tiếp cận | Đơn vị hàng có lọt theo hướng được phép, qua được lối và dùng được phương tiện được duyệt không? | Tổng thể tích còn đủ nhưng chiều rộng ô không phù hợp |
| Sức chứa | Sau lượng đang chiếm và các nhiệm vụ đã giữ chỗ, còn đủ mọi giới hạn không? | Còn chỗ trên màn hình nhưng đã có nhiệm vụ khác giữ chỗ |
| Điều kiện bảo quản | Vị trí có đáp ứng yêu cầu đã được chấp thuận và còn hiệu lực không? | Ô trống gần cửa bị chiếu nắng trong khi yêu cầu là tránh ánh sáng trực tiếp |
| Chính sách trộn | Có được trộn chủ hàng, mã hàng, lô, trạng thái hoặc quy cách không? | Cùng mã thương mại nhưng khác chủ sở hữu, vị trí không cho trộn |
| Khả năng thao tác | Người và phương tiện được phân công có quyền, năng lực và đường thực hiện hợp lệ không? | Vị trí hợp loại hàng nhưng đường vào đang bị khóa |

Các quy tắc cần có thứ tự giải quyết xung đột. Chẳng hạn, ưu tiên hàng lấy nhanh vào vùng gần đóng gói **không được vượt** quy tắc bảo quản hay giới hạn tải. Một ngoại lệ được người có thẩm quyền duyệt vẫn phải nêu rõ điều gì được phép thay đổi; không có quyền miễn trừ mọi giới hạn vật lý chỉ vì người dùng có vai trò quản lý.

Tài liệu Microsoft về chỉ dẫn vị trí minh họa việc tách nhiệm vụ kho khỏi quy tắc tìm vị trí lấy/đặt, cũng như gắn quy tắc với loại công việc và phạm vi kho. Bài này dùng cách tách tương tự để diễn đạt yêu cầu nghiệp vụ, không mô tả một bản cấu hình cụ thể. [Microsoft Learn: Control warehouse work by using work templates and location directives](https://learn.microsoft.com/en-us/dynamics365/supply-chain/warehousing/control-warehouse-location-directives).

## 3. Kích thước và sức chứa phải cùng cấp đo

### 3.1. Không dùng thể tích thay cho khả năng đặt vừa

Một ô rộng 60 cm không chứa được một thùng rộng 70 cm trong hướng đặt bắt buộc, dù thể tích thùng nhỏ hơn thể tích ô. Bản phân tích phải giữ kích thước ngoài của đơn vị hàng đã đóng gói, hướng đặt được phép, phần bảo vệ nhô ra và kích thước sử dụng của vị trí theo hồ sơ đã duyệt.

Không mặc định được xoay hoặc chồng hàng để làm phép tính đạt. Nếu hướng đặt, mức chồng hoặc thiết bị thao tác là điều kiện của sản phẩm/quy cách, đó là dữ liệu cần được xác nhận. Khi thiếu, phải tạo yêu cầu làm rõ chứ không tự gán phương án thuận tiện.

Thể tích hộp chữ nhật trong ví dụ được tính bằng `dài × rộng × cao`, sau khi đổi cùng đơn vị. Kết quả là một đại lượng phục vụ đối chiếu, **không phải bằng chứng đã kiểm xếp vừa**. Hàng có hình dạng khác hoặc bị biến dạng cần cách xác định quy cách được doanh nghiệp chấp thuận; không lấy một công thức hộp để kết luận khả năng khai thác thực tế.

### 3.2. Còn sức chứa theo nhiều chiều

Một vị trí có thể bị giới hạn đồng thời bởi số chỗ, khối lượng, thể tích, số thùng của quy cách và chính sách trộn. Phải đạt tất cả điều kiện áp dụng. Chỉ một chiều vượt giới hạn cũng đủ loại vị trí khỏi tập ứng viên.

Với một chiều sức chứa có phép cộng hợp lệ, có thể mô tả:

```text
Khả dụng để cấp thêm
= Giới hạn được duyệt
- Phần đang chiếm đã xác nhận
- Phần đã giữ cho nhiệm vụ khác còn hiệu lực
- Phần bị chặn riêng chưa tính vào hai nhóm trên
```

Các nhóm trừ phải được định nghĩa để **không đếm hai lần**. Một nhiệm vụ đã chuyển từ giữ chỗ sang đặt thực tế phải chuyển phần lượng tương ứng giữa hai nhóm, không để cùng tồn tại như hai lần chiếm chỗ. Nếu “giới hạn được duyệt” đã được giảm vì một ô hỏng thì không tiếp tục trừ chính ô đó như phần chặn riêng.

Cần kiểm lại sức chứa khi cấp nhiệm vụ và khi có thay đổi ảnh hưởng đến việc thực hiện. Chỉ tính lúc lập kế hoạch đầu ca sẽ bỏ sót nhiệm vụ đồng thời, hàng thực nhận khác khai báo hoặc vị trí bị khóa giữa chừng.

Tài liệu Microsoft nêu rõ giới hạn lưu vị trí phụ thuộc bản ghi quy tắc, số lượng và đơn vị; ví dụ của tài liệu còn xét công việc đưa hàng vào vị trí đang mở khi tính phần còn lại. Vì vậy người phân tích phải kiểm chứng cách cấu hình thực tế tính công việc mở, không mặc định mọi hệ thống đều trừ giữ chỗ theo cùng một cách. [Microsoft Learn: Location stocking limits](https://learn.microsoft.com/en-us/dynamics365/supply-chain/warehousing/location-stocking-limits).

### 3.3. Lấy bớt sản phẩm chưa chắc giải phóng chỗ thùng

Nếu lấy 10 cuốn khỏi một thùng 20 cuốn mà thùng vẫn nằm nguyên ở vị trí, chỗ thùng chưa trống. Khối lượng cả bì và thể tích chiếm chỗ cũng không mặc nhiên giảm một nửa. Cần hồ sơ quy cách sau thao tác hoặc bằng chứng thùng đã rời vị trí để giải phóng đúng đại lượng.

Điều này đặc biệt quan trọng khi kho vừa quản lý lượng sản phẩm để cấp đơn, vừa quản lý đơn vị chứa để bố trí chỗ. Lượng có thể cấp và sức chứa vị trí liên quan nhưng không phải một con số.

## 4. Dùng tần suất lấy để giảm thao tác, không phá điều kiện bảo quản

Tần suất lấy nên xuất phát từ một phép đo được thống nhất: số dòng lấy, số lượt ghé, số đơn vị lấy hay số đơn hàng trong một khoảng thời gian. Một sản phẩm xuất 1.000 chiếc trong một lần không nhất thiết gây nhiều lượt thao tác hơn sản phẩm xuất 100 chiếc qua 50 đơn nhỏ.

Hồ sơ phân nhóm cần nêu:

- Kho và phạm vi khách hàng được đo, không trộn mọi kho thành một hạng duy nhất.
- Khoảng quan sát, nguồn dữ liệu và cách xử lý ngày thiếu dữ liệu hoặc chiến dịch ngắn hạn.
- Đơn vị đo, kỳ cập nhật, người duyệt và thời điểm nhóm mới có hiệu lực.
- Mức tin cậy của dữ liệu cho sản phẩm mới hoặc nhu cầu bất thường.
- Chính sách vùng lấy trực tiếp, vùng dự trữ và điều kiện bổ sung giữa hai vùng.

Trong bài, nhóm nhanh/vừa/chậm chỉ là cách xếp ưu tiên theo số lượt lấy giả định. Không đồng nhất nhóm lấy nhanh với giá trị tiền cao, hạn dùng ngắn hay quyền xuất trước. Quy tắc chọn lô hoặc vòng quay hàng cần được duy trì độc lập.

| Tình huống | Cách đặt ưu tiên hợp lý | Điều cần tránh |
|---|---|---|
| Hàng lấy nhiều lượt, kích thước phù hợp | Ưu tiên vùng lấy trực tiếp đủ điều kiện, giữ phần dự trữ ở vùng phù hợp khác | Dồn toàn bộ lượng vào một ô vượt sức chứa |
| Hàng cồng kềnh, ít lượt lấy | Chọn khu có kích thước/thao tác phù hợp trước, sau đó so đường đi | Đưa lên ô nhỏ gần đóng gói chỉ vì còn thể tích |
| Hàng cần khu kín đã duyệt | Chỉ so các vị trí trong tập đáp ứng điều kiện đó | Đánh đổi yêu cầu bảo quản lấy vài mét quãng đường |
| Nhu cầu tăng theo chiến dịch | Lập quyết định bổ sung hoặc đổi bố trí có thời hạn và căn cứ | Di chuyển mọi lô chỉ vì số liệu một ngày tăng |
| Hàng đang bị chặn | Duy trì nhận giữ ở khu được phép, có chủ công việc giải quyết | Xếp vào vùng lấy nhanh rồi hy vọng người lấy nhớ ghi chú |

Chi phí cần xét cả vòng vận hành: đường đưa vào, đường lấy, số lần bổ sung và tắc nghẽn tại vùng lấy. Một phương án tiết kiệm đường đưa vào nhưng khiến mọi lượt lấy sau đó đi xa hơn chưa chắc tốt hơn. Ngược lại, đổi bố trí quá thường xuyên có thể làm tăng công việc di chuyển và rủi ro nhầm vị trí.

Không cần biến bài toán thành một thuật toán phần mềm. Sản phẩm phân tích trước hết là **bảng điều kiện đủ, thứ tự ưu tiên, quyền quyết định và bằng chứng nghiệm thu** mà vận hành có thể áp dụng nhất quán.

## 5. Từ đề xuất vị trí đến xác nhận hàng tại đích

```mermaid
flowchart TD
    A["Nhận đơn vị hàng và trạng thái đã kiểm"] --> B["Xác định quy cách cùng điều kiện bảo quản"]
    B --> C["Lọc vị trí theo giới hạn bắt buộc"]
    C --> D{"Còn vị trí hợp lệ?"}
    D -->|Không| E["Giữ tại nơi được phép và giao người xử lý"]
    D -->|Có| F["Xếp ưu tiên theo tần suất và thao tác"]
    F --> G["Giữ sức chứa cho đúng nhiệm vụ"]
    G --> H["Xác nhận nguồn và nhận thực hiện"]
    H --> I["Di chuyển theo chỉ dẫn có hiệu lực"]
    I --> J["Đối chiếu hàng, đích và điều kiện thực tế"]
    J --> K{"Đủ căn cứ chấp nhận đặt?"}
    K -->|Không| E
    K -->|Có| L["Chốt vị trí và chuyển giữ chỗ thành thực chiếm"]
    L --> M["Lưu lịch sử, cập nhật phần việc còn mở"]
```

Các trạng thái công việc cần tách được ít nhất: đề xuất, đã giữ chỗ, đã giao việc, đang thực hiện, chờ xử lý, đã xác nhận tại đích và đã hủy phần chưa thực hiện. Không cần dùng đúng các tên này trong mọi hệ thống, nhưng phải tránh một trạng thái “xong” che khuất hàng đang ở đâu.

Một bản ghi nghiệp vụ có thể gồm:

| Nhóm | Dữ liệu cần giữ | Lý do |
|---|---|---|
| Phạm vi hàng | Chủ hàng, mã đơn vị chứa, nội dung/lô, số lượng và đơn vị | Không đưa sai hàng của khách khác vào nhiệm vụ |
| Nguồn và đích | Mã vị trí, phiên bản chỉ dẫn, điều kiện đích đã đối chiếu | Phân biệt nơi dự kiến với nơi đã xác nhận |
| Quy tắc | Phiên bản quy cách, giới hạn, nhóm tần suất và lý do ưu tiên | Giải thích vì sao chọn vị trí tại thời điểm đó |
| Sức chứa | Phần giữ chỗ, trạng thái hiệu lực, phần đã chuyển thực chiếm | Không cấp cùng chỗ cho hai nhiệm vụ |
| Người và thao tác | Người nhận nhiệm vụ, thời điểm nhận nguồn, thời điểm đặt và người xác nhận | Xác định trách nhiệm khi nhiệm vụ bị gián đoạn |
| Bằng chứng | Mã sự kiện, nguồn, mã quét, kết quả kiểm và căn cứ sửa | Phân biệt một việc xảy ra với nhiều bản gửi dữ liệu |
| Ngoại lệ | Vị trí quan sát cuối, phần hàng bị ảnh hưởng, chủ xử lý, hạn tiếp theo | Không để hàng “biến mất” khi chưa đặt được |

Quét mã nguồn xác nhận điều gì phải được quy định: chỉ nhìn thấy thùng, đã lấy thùng khỏi nguồn, hay đã nhận giữ để di chuyển. Quét mã đích cũng chưa đủ nếu thùng chưa được đặt hoặc vị trí bị thay đổi điều kiện. Hệ thống cần lời xác nhận đúng loại thao tác và kiểm điều kiện liên quan, không chỉ kiểm chuỗi ký tự quét có tồn tại.

### Dữ liệu trùng, muộn và mất kết nối

- **Gửi lại cùng sự kiện đặt:** giữ vết tiếp nhận nhưng chỉ có một lần tăng thực chiếm và một lần kết thúc nhiệm vụ.
- **Sự kiện lấy khỏi nguồn đến sau sự kiện đặt đã xác minh:** bổ sung lịch sử, không tự đưa thùng quay về nguồn hoặc trừ đích lần nữa.
- **Có nhiệm vụ nhưng chưa biết người cũ đã di chuyển chưa:** không giải phóng giữ chỗ hoặc giao cùng thùng cho người thứ hai chỉ vì mất kết nối.
- **Vị trí bị khóa khi hàng đang di chuyển:** giữ hàng tại điểm được phép, xác minh tình trạng và ra chỉ dẫn mới có thẩm quyền; không đặt tạm vào ô bất kỳ rồi ghi đích cũ.
- **Nhận định vị trí trước đây sai:** giữ bản gốc, căn cứ sửa, thời điểm biết sai và kết quả kiểm thực tế; sửa dữ liệu không tự chứng minh đã có di chuyển vật lý mới.

GS1 phân biệt thời điểm nguồn khẳng định sự việc xảy ra với thời điểm sự kiện được ghi nhận trong kho dữ liệu. Đây là một gợi ý hữu ích khi tách thời điểm đặt thực tế khỏi thời điểm đồng bộ; bài học không dùng chuẩn dữ liệu đó để suy rằng mọi bản tin đều đã được doanh nghiệp chấp nhận. [GS1: ObjectEvent](https://ref.gs1.org/epcis/ObjectEvent).

## 6. Ví dụ hoàn chỉnh: hàng lấy nhanh không còn đủ chỗ gần cửa xuất

### 6.1. Dữ kiện và chính sách đã chốt

Kho W1 tiếp nhận bảy đơn vị hàng tại khu IN-01 trong ngày D. Tất cả đều là hàng thông thường không nguy hiểm. Kho đã nhận giữ cả bảy; bộ phận kiểm chấp nhận sáu đơn vị vào luồng lưu thường, còn D1 có vết ẩm ngoài thùng nên chờ kết luận riêng tại Q-01. Không suy rằng sản phẩm bên trong D1 đã hỏng.

| Đơn vị | Chủ hàng và nội dung | Quy cách ngoài | Khối lượng cả bì | Thể tích | Nhu cầu và điều kiện |
|---|---|---|---:|---:|---|
| A1, A2, A3 | CH-A; mỗi thùng 20 cuốn sổ mã A, cùng lô LA | Mỗi thùng 50 × 40 × 30 cm | Mỗi thùng 8 kg | Mỗi thùng 0,06 m³ | 35 lượt lấy/ngày trong kỳ giả định; lưu khô trên kệ được duyệt |
| B1, B2 | CH-B; mỗi thùng sáu hộp nhựa mã B | Mỗi thùng 75 × 60 × 40 cm | Mỗi thùng 12 kg | Mỗi thùng 0,18 m³ | Hai lượt lấy/ngày; không cho xoay khỏi hướng đã duyệt |
| C1 | CH-A; 10 cuốn nhật ký bìa trang trí mã C | 50 × 40 × 20 cm | 4 kg | 0,04 m³ | Tám lượt lấy/ngày; tủ kín sạch, tránh ánh sáng trực tiếp theo yêu cầu đã chấp thuận |
| D1 | CH-A; 10 cuốn sách mã D | 50 × 40 × 40 cm | 6 kg | 0,08 m³ | Chờ kiểm do vết ẩm ngoài thùng; chưa được đưa vào luồng cấp dùng |

Tổng là **bảy đơn vị, 58 kg, 0,66 m³**. Sáu đơn vị được phép lưu thường tương ứng **52 kg, 0,58 m³**; D1 ở khu chờ tương ứng **6 kg, 0,08 m³**. Không cộng số cuốn và số hộp nhựa thành một đại lượng sản phẩm chung.

Các giới hạn dưới đây đã được người có trách nhiệm của kho phê duyệt cho bài tập; người học chỉ kiểm tính nhất quán, không tự thiết kế hay xác nhận tải an toàn của kệ.

| Vị trí | Điều kiện/hướng đặt được duyệt | Giới hạn áp dụng | Đang chiếm trước lô mới | Giữ chỗ của việc khác |
|---|---|---|---|---|
| F-01, vùng lấy nhanh | Một chỗ nhận một thùng quy cách A; không nhận thùng B; cùng chủ/mã/lô | Ba chỗ; 35 kg; 0,18 m³ | Một thùng A-OLD: một chỗ, 8 kg, 0,06 m³ | X1 từ lô trước: một chỗ, 8 kg, 0,06 m³, còn hiệu lực |
| R-01, vùng dự trữ | Mỗi chỗ sử dụng 70 × 60 × 45 cm; cho quy cách A; không nhận B theo chiều dài | Ba chỗ; 70 kg; 0,75 m³ | Một đơn vị: một chỗ, 10 kg, 0,12 m³ | Không |
| L-01, vùng hàng lớn | Mỗi chỗ sử dụng 80 × 65 × 45 cm; hợp B | Hai chỗ; 60 kg; 0,50 m³ | B-OLD: một chỗ, 15 kg, 0,20 m³ | Không |
| L-02, vùng hàng lớn | Một chỗ sử dụng 80 × 65 × 45 cm; hợp B | Một chỗ; 30 kg; 0,20 m³ | Không | Không |
| D-01, tủ kín sạch | Mỗi chỗ sử dụng 55 × 45 × 25 cm; phù hợp C | Hai chỗ; 12 kg; 0,10 m³ | C-OLD: một chỗ, 4 kg, 0,04 m³ | Không |
| Q-01, khu chờ được kiểm soát | Chỉ cho phần hàng chờ quyết định; không cấp cho đơn xuất | Còn chỗ đã được xác minh cho D1 | Không tính chung với chỗ lưu thường | Giữ riêng cho hồ sơ D1 |

Kích thước bảng là kích thước sử dụng theo từng chỗ, không phải kích thước toàn kệ. Các chính sách không trộn của ví dụ đã được kiểm trước; không tự lấy ưu tiên tần suất để cho phép trộn ngoài bảng. Không có nhiệm vụ xuất hoặc giải phóng chỗ khác được giả định sẽ hoàn tất trước lúc đặt.

### 6.2. Phương án bị loại và phương án được duyệt

**Đề nghị thứ nhất: đưa cả A1, A2, A3 vào F-01 vì A lấy nhanh.** Không đạt. Sau một chỗ đang chiếm và một chỗ X1 đã giữ, F-01 chỉ còn một chỗ và 0,06 m³; tần suất không làm ba thùng chiếm thành một chỗ.

**Đề nghị thứ hai: đưa B2 vào R-01 vì R-01 còn tổng thể tích.** Không đạt. Với hướng đặt cố định 75 × 60 × 40 cm, chiều dài ngoài của thùng là 75 cm nhưng chiều dài sử dụng của R-01 chỉ là 70 cm. Dù thể tích còn lại lớn, không được xoay để chữa kết quả khi quy cách không cho phép.

**Đề nghị thứ ba: đặt C1 gần vùng lấy nhanh và ghi chú che sáng.** Không đạt. Vị trí đó chưa có căn cứ đáp ứng yêu cầu tủ kín sạch đã chấp thuận. Ghi chú thao tác không tự biến một ô thường thành vị trí bảo quản đạt điều kiện.

Phương án cuối:

| Nhiệm vụ | Phạm vi | Đích | Kiểm sức chứa sau phân bổ | Lý do chọn |
|---|---|---|---|---|
| PA-01 | A1 nguyên thùng | F-01 | Hai chỗ thực tế sau đặt và một chỗ X1 giữ; 24 kg/0,18 m³ gồm cả giữ chỗ | Dùng chỗ lấy nhanh còn hợp lệ cho một phần hàng A |
| PA-02, PA-03 | A2 và A3, mỗi nhiệm vụ một thùng | R-01 | Ba chỗ gồm đơn vị cũ và hai A; 26 kg/0,24 m³ | Dự trữ phần chưa có chỗ lấy nhanh; giữ lô và lượng để bổ sung sau |
| PB-01 | B1 | L-01 | Hai chỗ; 27 kg/0,38 m³ | Đủ hình học và sức chứa, dùng cùng vùng hàng lớn |
| PB-02 | B2 | L-02 | Một chỗ; 12 kg/0,18 m³ | L-01 hết chỗ sau B1; không ép vào vị trí không phù hợp |
| PC-01 | C1 | D-01 | Hai chỗ; 8 kg/0,08 m³ | Điều kiện tủ kín được ưu tiên trước khoảng cách lấy |
| HQ-01 | D1, giữ chờ | Q-01 | Theo hồ sơ khu chờ riêng | Chưa có quyết định giải phóng, không tạo lượng cấp dùng |

Không được cộng X1 như một đơn vị trong lô bảy đơn vị mới. X1 là giữ chỗ của lô trước, chỉ tham gia phép tính sức chứa F-01. Tại thời điểm A1 đặt xong, nếu X1 chưa đặt thì F-01 có **hai thùng thực tế** gồm A-OLD và A1, cùng **một phần giữ chỗ**, không phải ba thùng thực tế.

### 6.3. Nhật ký thực hiện và phần việc đang mở

| Mốc sự việc | Bằng chứng và diễn biến | Kết quả được ghi |
|---|---|---|
| 08:00 | Tiếp nhận bảy đơn vị tại IN-01; hồ sơ kiểm cho sáu vào lưu thường, D1 chờ | Nhận giữ bảy không đồng nghĩa đưa bảy vào tồn cấp dùng |
| 08:10 | Người điều phối chốt các nhiệm vụ và giữ sức chứa tương ứng | Có phương án được duyệt; hàng vẫn chưa được ghi ở các đích |
| 08:20 | Người thực hiện xác nhận đặt A1 tại F-01; thiết bị tạm ngoại tuyến | Sự việc đặt chờ đồng bộ; giữ được bằng chứng gốc và người thực hiện |
| 08:22 | A2 được đặt và xác nhận tại R-01 | Chuyển đúng một thùng A từ nguồn sang đích |
| 08:24 | A3 đã rời IN-01 nhưng lối đến R-01 tạm bị khóa; đặt tại điểm trung gian T-01 được phép | Nhiệm vụ PA-03 chờ xử lý; người thực hiện giữ A3 tại T-01, chỗ R-01 vẫn dành cho PA-03 |
| 08:25–08:30 | B1, B2, C1 được xác nhận ở đích tương ứng; D1 được xác nhận giữ tại Q-01 | Không dùng kết quả của C1 hoặc B1 để đóng PA-03 |
| 08:35 | Máy chủ nhận sự kiện đặt A1 hai lần, cùng định danh; sau đó nhận bản ghi lấy A1 khỏi IN-01 có thời điểm sớm hơn | Một lần đặt, một lần chuyển giữ chỗ sang thực chiếm; bản nguồn đến muộn không đưa A1 về IN-01 |
| 09:00 | Lối được mở; đúng người nhận tiếp tục PA-03, đặt A3 và xác nhận tại R-01 | PA-03 hoàn tất; lịch sử T-01 được giữ lại, không ghi rằng A3 ở R-01 từ 08:24 |

Báo cáo sau 09:00 đối chiếu được **sáu đơn vị lưu thường + một D1 chờ = bảy đơn vị đã nhận giữ**. Khối lượng và thể tích theo hồ sơ lô mới lần lượt là **52 + 6 = 58 kg** và **0,58 + 0,08 = 0,66 m³**. Những số này không thay cho kết quả kiểm hàng bên trong hay xác nhận D1 được sử dụng.

Hồ sơ PA-03 phải có chủ xử lý và bước tiếp theo khi lối bị khóa. Không hủy PA-03 để nhả chỗ rồi giao A3 lần nữa cho người khác trong khi chưa biết người cũ đã đặt thùng ở đâu. Nếu muốn đổi đích, phải chấp thuận đích mới và chuyển giữ chỗ có kiểm soát, không tạo hai nhiệm vụ cùng giữ một đơn vị hàng.

### 6.4. Khi phát sinh lấy hàng và COD sau lưu trữ

Ngày D+1, đơn thương mại DH-92 được cấp 10 cuốn sổ mã A từ A1, theo một thao tác mở thùng đã được phép. A1 còn 10 cuốn ở F-01; thùng vẫn chiếm một chỗ và không được tự giải phóng nửa chỗ, nửa thể tích hoặc nửa khối lượng cả bì.

Phần xuất được đóng thành hai kiện mới: K-92A chứa sáu cuốn, COD 300.000 đồng; K-92B chứa bốn cuốn, COD 200.000 đồng. Hai kiện thuộc vận đơn VD-92 nhưng có kết quả và lần giao riêng. K-92A giao thành công, có POD đúng phạm vi và thu 300.000 đồng. K-92B bị từ chối, sau đó hoàn theo quyết định; không ghi đã thu 200.000 đồng chỉ vì đã lấy hàng khỏi vị trí.

Sự kiện thu của K-92A được gửi lại cùng định danh, khiến danh sách bản tin thô hiện hai dòng 300.000. Sau nhận diện bản gửi lại, thực thu vẫn là **300.000 đồng**, không phải 600.000. Bảng kê nộp tiền được quỹ xác nhận **290.000 đồng**, nên chênh chưa giải quyết là **10.000 đồng**. Việc PA-01 đã hoàn tất trước đó không đóng hồ sơ COD này.

Các liên kết cần giữ là A1/lô LA → phần sản phẩm đã lấy → K-92A/K-92B → vận đơn và lần giao → POD/khoản thu/bảng kê. Không kéo một kết quả giao ngược thành “A1 đã giao hết” hoặc “vị trí F-01 đã trống”. Chỉ dẫn bổ sung A2 từ R-01 sang F-01 vẫn phải kiểm chỗ còn lại; A1 còn ở đó và X1 còn giữ chỗ thì chưa có chỗ trống để đưa thêm nguyên thùng vào.

### 6.5. Vì sao chọn cách tổ chức này?

1. **Tách ràng buộc khỏi ưu tiên:** A lấy nhanh nhưng chỉ dùng một chỗ đủ điều kiện; C phải vào khu phù hợp dù không gần nhất. Cách này giải thích được cả quyết định chọn lẫn lý do loại.
2. **Tách giữ chỗ khỏi thực tế:** X1 và PA-03 ngăn cấp quá sức chứa nhưng không bị báo thành hàng đã nằm ở đích. Khi sự kiện đặt được chấp nhận, giữ chỗ chuyển trạng thái thay vì cộng thêm một lần chiếm.
3. **Tách lượng sản phẩm khỏi đơn vị chứa:** lấy 10 cuốn không làm thùng biến mất. Kho vừa biết lượng còn để cấp, vừa biết chỗ nào thực sự còn trống.
4. **Giữ bằng chứng qua gián đoạn:** T-01 và dữ liệu ngoại tuyến được ghi rõ, giúp tìm A3 và nhận diện bản gửi lại mà không tự tạo di chuyển giả.
5. **Giữ độc lập nhận giữ, chất lượng và tiền:** D1 có nơi giữ dù chưa cấp dùng; POD và chênh COD có luồng xử lý riêng dù việc lưu trữ đã kết thúc.

## 7. Quy tắc và tiêu chí nghiệm thu

Bộ tiêu chí sau dành cho cấu hình giả định của bài; khi áp dụng ở kho thực phải thay bằng quy tắc đã được người có thẩm quyền xác nhận.

| Mã | Dữ kiện kiểm | Kết quả đạt |
|---|---|---|
| AC-01 | Ba thùng A cùng được đề nghị F-01, nhưng chỉ một chỗ khả dụng | Chỉ một thùng được giữ chỗ tại F-01; phần còn lại có đích khác hợp lệ hoặc hồ sơ chờ |
| AC-02 | B2 nhỏ hơn tổng thể tích R-01 nhưng không phù hợp kích thước sử dụng theo hướng cho phép | R-01 bị loại; báo rõ chiều không đạt, không tự xoay |
| AC-03 | C1 lấy nhanh hơn B nhưng chỉ D-01 đáp ứng điều kiện tủ kín | Ưu tiên trong tập đạt điều kiện, không ép C1 ra vùng thường |
| AC-04 | Hai nhiệm vụ cùng xin một chỗ cuối | Chỉ nhiệm vụ có giữ chỗ hợp lệ được cấp; nhiệm vụ kia chờ/chọn đích khác, không tạo vượt sức chứa |
| AC-05 | D1 còn một lý do chặn hiệu lực | Không tạo nhiệm vụ lưu thường hoặc lượng cấp dùng; nhận giữ và vị trí chờ vẫn được theo dõi |
| AC-06 | Nhận sự kiện đặt A1 hai lần cùng định danh | Thực chiếm tăng một lần; giữ chỗ chuyển một lần; kết quả nhiệm vụ không nhân đôi |
| AC-07 | Nhận bản ghi nguồn của A1 sau khi đặt đã được xác minh | Giữ lịch sử theo sự việc; không làm vị trí hiện tại quay lại nguồn |
| AC-08 | A3 ở T-01 do lối bị khóa | Truy được A3/người giữ/phần việc còn mở; không báo đã ở R-01 hoặc tự cấp nhiệm vụ trùng |
| AC-09 | Chỉ lấy bớt sản phẩm khỏi A1, thùng còn nằm tại F-01 | Giảm lượng sản phẩm đúng phạm vi; không tự giải phóng chỗ thùng |
| AC-10 | Đổi đích một nhiệm vụ đang thực hiện | Có căn cứ người cũ dừng/đồng ý, đích mới hợp lệ và xử lý giữ chỗ không đếm hai lần |
| AC-11 | Kiểm tra báo cáo sau 09:00 | Đối chiếu được bảy đơn vị/58 kg/0,66 m³ theo lô mới, trong đó sáu thường và một chờ, không cộng X1 |
| AC-12 | K-92A giao, K-92B hoàn, bản thu bị gửi lại và nộp thiếu | Không đóng cả vận đơn bằng một POD; thực thu 300.000, nộp 290.000, chênh 10.000 độc lập với vị trí F-01 |

Mỗi tiêu chí nên chỉ ra cách quan sát kết quả trên hồ sơ hoặc tại điểm thao tác. Một thông báo “thành công” nhưng không truy được đơn vị hàng, người thực hiện, mốc chấp nhận và phần giữ chỗ đã xử lý chưa đủ để nghiệm thu.

## Lỗi thường gặp và cách sửa

| Cách làm sai | Hệ quả trong vận hành | Cách sửa cụ thể |
|---|---|---|
| Chọn ô gần nhất trước, tính điều kiện sau | Người thực hiện tới đích mới phát hiện không đặt được hoặc sai bảo quản | Lọc đủ điều kiện trước, lưu lý do loại, rồi xếp ưu tiên trong tập còn lại |
| So thể tích mà bỏ qua kích thước và hướng đặt | Thùng đủ “mét khối” trên bảng nhưng không vào được ô | Giữ kích thước ngoài/quy cách/hướng được duyệt và xác minh khả năng tiếp cận |
| Bỏ qua công việc đã giữ chỗ | Hai nhiệm vụ cùng đến một ô, gây chuyển vòng hoặc ghi sai đích | Tính phần cam kết còn hiệu lực và chuyển nó sang thực chiếm đúng một lần khi đặt |
| Xếp nhóm lấy nhanh bằng doanh thu hoặc tổng số chiếc mà không định nghĩa phép đo | Bố trí sai đối tượng gây nhiều lượt đi và nhiều lần bổ sung | Chốt đơn vị tần suất, kỳ quan sát và phạm vi kho; lưu căn cứ đổi nhóm |
| Đặt vào kệ là tự động bỏ mọi chặn chất lượng | Hàng đang chờ bị cấp cho đơn xuất | Tách trạng thái vị trí khỏi quyền sử dụng, chỉ giải phóng lý do chặn qua quyết định đúng thẩm quyền |
| Mất mạng thì hủy nhiệm vụ cũ và giao lại ngay | Hai người cùng tìm/di chuyển một thùng, giữ chỗ hoặc số lượng bị nhân đôi | Xác minh nhận giữ và kết quả của người cũ, chỉ chuyển phần chưa thực hiện có căn cứ |
| Lấy nửa sản phẩm thì trả nửa chỗ thùng | Đề xuất thêm thùng vào chỗ chưa thực sự trống | Tách lượng nội dung khỏi đơn vị chứa; giải phóng chỗ theo quy cách sau thao tác hoặc thùng rời thực tế |
| Dùng một nhãn hoàn tất cho lưu trữ, giao hàng và COD | Đã xếp hàng bị hiểu thành đã giao/đã thu hoặc đã đối soát | Giữ từng kết quả đúng đối tượng, nối qua phần hàng và chứng từ thay vì sao chép trạng thái |

## Bài thực hành

### Bài 1 — Một vị trí đủ thể tích nhưng không đủ hình học

Kho có hai thùng T1 và T2, mỗi thùng 70 × 50 × 40 cm, 15 kg, thể tích 0,14 m³. Không được đổi hướng đặt ngoài thứ tự dài–rộng–cao đã duyệt. Vị trí P có hai chỗ sử dụng 65 × 60 × 45 cm, tổng giới hạn 50 kg/0,40 m³; đang trống. Vị trí R có hai chỗ sử dụng 75 × 55 × 45 cm, tổng giới hạn 40 kg/0,30 m³; một chỗ đã được nhiệm vụ khác giữ cho thùng 15 kg/0,14 m³. Cả hai vị trí đều đạt điều kiện bảo quản và chính sách trộn.

Hãy lập bảng khả dụng theo số chỗ/khối lượng/thể tích, chọn phạm vi có thể đưa vào vị trí và ghi phần cần chờ. Không tự giả định nhiệm vụ đang giữ chỗ sẽ bị hủy.

### Bài 2 — Tần suất tăng nhưng điều kiện chưa thay

Mã hàng C đang được lưu trong tủ kín do yêu cầu đã chấp thuận. Tần suất từ bốn lên 30 lượt lấy/ngày trong tuần chiến dịch. Có một ô gần khu đóng gói còn đủ số chỗ và kích thước, nhưng ô không thuộc khu tủ kín được duyệt. Tủ hiện còn một chỗ hợp lệ; có hai thùng C mới cần đưa vào. Một nhân viên đề nghị đặt cả hai ở ô gần và ghi “ưu tiên xuất sớm”.

Hãy phân biệt dữ kiện đủ và thiếu, đưa ra phương án tạm có thể nghiệm thu, đồng thời nêu thông tin cần trình nếu muốn thay bố trí lâu hơn.

### Bài 3 — Đặt ngoại tuyến rồi phát sinh dữ liệu muộn

Nhiệm vụ M-31 đưa thùng A31 gồm 20 cuốn sổ từ IN đến F. F có hai chỗ: một chỗ do A30 đang chiếm, một chỗ giữ cho M-31. Lúc 09:00, người thực hiện đặt A31 tại F và lưu bằng chứng trên thiết bị ngoại tuyến. Lúc 09:05, điều phối chưa thấy dữ liệu nên đề nghị tạo M-32 cũng đưa A31 vào F. Lúc 09:20 máy chủ nhận sự kiện đặt M-31 hai lần, sau đó nhận bản ghi lấy A31 khỏi IN có thời điểm 08:55. Lúc 10:00 một thao tác hợp lệ lấy sáu cuốn khỏi A31, thùng còn ở F. Sáu cuốn được đóng thành kiện K31, COD 180.000 đồng; K31 giao có POD hợp lệ, khoản thu 180.000 được gửi lại cùng mã; quỹ xác nhận nhận 175.000.

Hãy lập kết quả tại 09:05, 09:20 và sau 10:00; nêu số chỗ F, lượng A31 còn trong thùng và kết quả COD. Chỉ ra điều nào chưa thể kết luận chỉ từ một bản quét.

### Bài 4 — Thay điều kiện đích trong lúc có nhiệm vụ ngoại tuyến

Tình huống độc lập với ví dụ chính. Hai thùng T4 và T5 cùng loại, cùng chủ và lô được phép trộn; mỗi thùng 60 × 40 × 50 cm, 12 kg, 0,12 m³. Chúng đã được kiểm cho lưu thường. P có hai chỗ, mỗi chỗ 65 × 45 × 55 cm, giới hạn chung 30 kg/0,30 m³; T0 của lô cũ đang chiếm một chỗ hợp lệ, 10 kg/0,10 m³; chính sách cho phép T4 dùng chỗ còn lại cùng T0. R có một chỗ cùng kích thước, giới hạn 15 kg/0,15 m³, đang trống. Cả P và R ban đầu đều đạt điều kiện bảo quản.

Lúc 13:00, điều phối duyệt M4 đưa T4 từ IN vào P và M5 đưa T5 từ IN vào R; mỗi nhiệm vụ có giữ chỗ riêng. T4 được đặt đúng P lúc 13:05 và lưu bằng chứng trên thiết bị ngoại tuyến. Lúc 13:08, R bị khóa do cửa tiếp cận không sử dụng được, chưa có quyết định đích thay thế; T5 chưa rời IN. Tại 13:10, máy chủ chưa có bằng chứng đặt T4, chỉ biết M4 đang thực hiện và R đã khóa. Lúc 13:15, một người đề nghị hủy M4, dành P cho T5 và đưa T4 sang R để “chạy theo tần suất mới”. Tại 13:25, máy chủ tiếp nhận và xác minh bằng chứng đặt T4 tại 13:05; bản gửi lại cùng mã tới ngay sau đó. R được kiểm mở lại lúc 14:00, người có quyền chấp thuận tiếp tục M5 sau kiểm điều kiện; T5 được đặt và xác nhận tại R lúc 14:10.

Hãy nộp: (a) bảng kết quả tại mốc dữ liệu 13:10 và 13:25, ghi riêng điều đã biết với điều chưa xác minh; (b) quyết định đối với đề nghị 13:15 và chủ xử lý T5; (c) bảng thực chiếm cuối 14:10 theo chỗ/kg/m³, tách lô mới khỏi T0; (d) ba tiêu chí nghiệm thu ngăn cấp chỗ hoặc di chuyển trùng. Không suy rằng R được mở trước 14:00 hay coi giữ chỗ là hàng đã nằm tại R.

<details>
<summary>Đáp án gợi ý Bài thực hành 1–4</summary>

1. **Bài 1 — Hình học trước sức chứa cộng:** P còn đủ cả 50 kg và 0,40 m³ nhưng chiều dài sử dụng 65 cm không đạt thùng 70 cm. R còn một chỗ, 25 kg và 0,16 m³ sau giữ chỗ; chỉ đủ một thùng mới. Có thể cấp T1 hoặc T2 theo thứ tự ưu tiên đã chốt, thùng còn lại phải có nơi giữ và chủ xử lý. Không ghi cả hai ở R chỉ vì khối lượng cộng hai thùng bằng 30 kg mà quên nhiệm vụ cũ.

   | Vị trí | Chỗ có thể cấp thêm | Kg có thể cấp thêm | m³ có thể cấp thêm | Quyết định |
   |---|---:|---:|---:|---|
   | P | 2 | 50 | 0,40 | Loại cả T1/T2 vì 70 cm vượt chiều sử dụng 65 cm |
   | R | 1 | 25 | 0,16 | Chỉ cấp một T1 hoặc T2, giữ nguyên cam kết cũ |

   Sau cấp một thùng vào R, tổng gồm một phần giữ cũ và một phần mới là hai chỗ/30 kg/0,28 m³. Thùng còn lại không được ghi ở R; hồ sơ chờ phải chỉ ra nơi thực giữ và người tìm phương án.

2. **Bài 2 — Ưu tiên không đổi điều kiện:** Tần suất mới có thể thay thứ tự ưu tiên, không thay điều kiện bảo quản. Có thể phân một thùng vào chỗ tủ còn lại, thùng kia giữ ở khu chờ đã được phép trong lúc tìm chỗ tương thích hoặc phương án có người duyệt. Không tự cho rằng xuất sớm khiến điều kiện tủ kín hết cần thiết. Hồ sơ xem xét lâu dài cần kỳ nhu cầu, số lượt và mức tin cậy, phương án vị trí đạt điều kiện, sức chứa, chi phí bổ sung/di chuyển và thời hạn áp dụng. Nếu muốn sửa chính yêu cầu bảo quản, cần căn cứ và thẩm quyền riêng, không chỉ quyết định tối ưu kho.

   Dữ kiện đủ để bác đề nghị đặt hai thùng ở ô thường là yêu cầu tủ kín còn hiệu lực và ô đó không đạt. Để duyệt phương án lâu dài còn phải kiểm kích thước/tải và chính sách trộn của vị trí thay thế, số thùng thực tế, năng lực đã dành và bằng chứng điều kiện bảo quản. Không được ghi “đã đưa vào tủ” khi mới chỉ phân một chỗ.

3. **Bài 3 — Phân biệt kết quả ngoài hiện trường với dữ liệu đã biết:** Tại 09:05, điều phối phải xác minh M-31 và nhận giữ ngoài hiện trường, không cấp song song M-32 hoặc giải phóng chỗ chỉ vì chưa đồng bộ. Sau xác minh bản đặt tại 09:20, F thực có A30/A31 chiếm hai chỗ; giữ chỗ M-31 đã chuyển sang thực chiếm, không cộng thành ba. Hai bản gửi là một sự kiện; bản nguồn đến sau không đưa A31 về IN. Sau lấy, A31 còn 14 cuốn nhưng vẫn chiếm một chỗ; không tự suy khối lượng cả bì hay thể tích mới. POD của K31 xác nhận đúng kiện xuất, không xác nhận A31 đã trống. COD thực thu 180.000, quỹ nhận 175.000, chênh 5.000 đồng; bản gửi lại không làm thực thu thành 360.000. Việc quét mã F mà không có xác nhận đặt đúng A31 chưa đủ chứng minh thùng đã được đặt ở F.

   | Mốc dữ liệu/đánh giá | Nhiệm vụ và chỗ F | Lượng A31 và nghĩa vụ tiền |
   |---|---|---|
   | 09:05 | Máy chủ biết một chỗ A30 thực chiếm và một chỗ dành M-31; chưa đủ căn cứ báo M-31 xong hay cấp M-32 | Chưa ghi giảm 20 cuốn chỉ từ mất kết nối; giao người xác minh thùng và bằng chứng M-31 |
   | 09:20, sau xác minh | Hai chỗ thực chiếm A30/A31; phần giữ M-31 kết thúc bằng chuyển sang thực chiếm một lần | A31 có 20 cuốn trước thao tác lấy; bản gửi lại không thêm thùng |
   | Sau 10:00 và sau các chứng từ giao/thu/nộp nêu trong đề | A31 vẫn chiếm một chỗ; F không có chỗ trống mới | A31 còn 14 cuốn; K31 có sáu cuốn; thực thu 180.000, nộp 175.000, chênh 5.000 đồng |

   Không gán việc giao và nộp tiền vào đúng 10:00 vì đề chỉ định thời điểm lấy lúc đó; kết quả COD là sau khi đã có đủ các chứng từ tương ứng. Một mã quét đơn lẻ cũng không xác nhận nội dung, quyền cấp dùng hoặc số đo cả bì mới.

4. **Bài 4 — Giữ sự thật và căn cứ thay đổi riêng:**

   | Mốc dữ liệu | T4/P | T5/R và việc còn mở |
   |---|---|---|
   | 13:10 | T0 đã xác nhận ở P; một chỗ giữ M4 còn hiệu lực. Chưa xác minh kết quả T4 nên không báo P trống hoặc T4 chắc chắn ở IN | T5 chưa rời IN; R bị khóa. M5 chờ xử lý, phần dành R không cho nhiệm vụ khác dùng tùy tiện và không cho phép đặt vào đích đang khóa |
   | 13:25 | Có căn cứ T4 ở P từ 13:05; P có hai thực chiếm T0/T4. M4 chỉ chuyển giữ chỗ một lần dù nhận hai bản gửi | T5 vẫn ở IN theo dữ kiện đề; M5 chưa hoàn tất. R vẫn khóa; người điều phối là chủ tìm phương án và người giữ T5 tại IN được ghi rõ |

   Bác đề nghị 13:15: tần suất mới không làm R đang khóa thành đích hợp lệ, và chưa biết kết quả M4 không cho phép hủy giữ chỗ rồi cấp P cho T5. Trước 13:25 cần xác minh với người thực hiện M4; sau 13:25 đã có căn cứ T4 thực ở P. Nếu muốn di chuyển T4 đi tiếp phải có nhiệm vụ hợp lệ mới, nguồn thực tế và sức chứa đích, không sửa đích M4 để giả rằng T4 chưa từng ở P.

   | Vị trí sau 14:10 | Tập thực chiếm | Chỗ | Kg | m³ | Phần dành của M4/M5 |
   |---|---|---:|---:|---:|---|
   | P | T0 và T4 | 2 | 22 | 0,22 | M4 đã chuyển sang thực chiếm; không giữ thêm lần nữa |
   | R | T5 | 1 | 12 | 0,12 | M5 đã chuyển sang thực chiếm sau xác nhận đặt |
   | Riêng lô mới | T4 và T5 | 2 đơn vị | 24 | 0,24 | Không cộng T0 vào lô mới |

   P vẫn còn 8 kg/0,08 m³ theo hai chiều cộng nhưng hết chỗ, nên không đủ điều kiện cấp thêm một thùng. R còn 3 kg/0,03 m³ nhưng cũng hết chỗ. Ba tiêu chí nghiệm thu: gửi lại sự kiện M4 không tăng thực chiếm lần hai; khi R khóa thì M5 không được xác nhận đặt hoặc tự đổi đích; báo cáo cuối chỉ có T4/P và T5/R, truy được lịch sử chờ và quyết định mở lại, không có nhiệm vụ thứ hai cùng sở hữu T4/T5.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao thể tích thùng nhỏ hơn phần thể tích còn lại của vị trí chưa đủ để cho phép đưa thùng vào?
2. “35 lượt lấy/ngày” khác “35 sản phẩm xuất/ngày” thế nào khi chọn vùng lấy nhanh?
3. Một nhiệm vụ đã được xác minh đặt xong phải tác động ra sao lên giữ chỗ và thực chiếm?
4. Hàng đã được đặt vào kệ nhưng còn một lý do chặn chất lượng có được tự động cấp cho đơn xuất không?
5. Lấy bớt 10 trong 20 sản phẩm của một thùng có cho phép giải phóng nửa chỗ thùng không?
6. Vì sao POD và số COD thực thu của kiện xuất không thể dùng làm bằng chứng vị trí nguồn đã trống?

<details>
<summary>Đáp án gợi ý Câu hỏi tự kiểm tra 1–6</summary>

1. Còn phải kiểm kích thước sử dụng theo từng chỗ, hướng được phép, lối tiếp cận, tải, trạng thái và bảo quản. Thể tích là một đại lượng cộng, không chứng minh một hình cụ thể đặt vừa hoặc được phép thao tác.
2. Lượt lấy phản ánh số lần thao tác/ghé theo định nghĩa đã chốt; số sản phẩm có thể dồn trong ít lượt. Cần dùng cùng đơn vị và kỳ đo để so mức lợi ích của vùng nhanh, không đổi sang doanh thu hoặc lượng xuất cho thuận tiện.
3. Chuyển đúng phần giữ chỗ sang thực chiếm một lần, kết thúc phần cam kết đã được thực hiện và giữ lịch sử. Cộng thực chiếm mà không chuyển phần giữ tương ứng sẽ đếm hai lần, còn xóa giữ trước xác minh có thể cấp trùng.
4. Không. Vị trí nói hàng ở đâu, còn quyền sử dụng phụ thuộc các quyết định chất lượng và điều kiện khác. Kho vẫn cần người giữ và đích hợp lệ nhưng chỉ giải phóng đúng phạm vi qua người có quyền.
5. Không nếu thùng vẫn ở nguyên chỗ. Lượng nội dung giảm nhưng đơn vị chứa còn chiếm chỗ; khối lượng cả bì/thể tích sau thao tác cần căn cứ riêng, không tự chia theo tỷ lệ sản phẩm.
6. POD và COD gắn với phần hàng đã được đóng thành kiện xuất và lần giao tương ứng. Thùng nguồn có thể còn nội dung, vỏ hoặc phần giữ chỗ khác; phải có bằng chứng thao tác và vị trí riêng để xác nhận trống.

</details>

## Checklist nghiệm thu

- [ ] Mỗi nhiệm vụ nêu đúng đơn vị hàng, chủ hàng, lô, nguồn, đích và phần lượng được phép di chuyển.
- [ ] Kích thước ngoài/hướng đặt và kích thước sử dụng của từng chỗ được kiểm trước khi so ưu tiên.
- [ ] Mọi chiều sức chứa áp dụng đều đạt sau khi trừ thực chiếm, giữ chỗ và chặn riêng không đếm trùng.
- [ ] Điều kiện bảo quản, chính sách trộn và quyền thao tác có căn cứ cùng phiên bản đang hiệu lực.
- [ ] Tần suất được định nghĩa theo đơn vị/kỳ đo và chỉ xếp ưu tiên trong tập vị trí đã đạt điều kiện.
- [ ] Khi đích hoặc đường bị khóa, hồ sơ giữ được hàng/người giữ/nơi chờ và người quyết định bước tiếp.
- [ ] Sự kiện đặt được gửi lại chỉ chuyển giữ chỗ sang thực chiếm một lần; bản nguồn đến muộn không kéo lùi vị trí.
- [ ] Báo cáo tách mốc sự việc khỏi mốc nhận dữ liệu, không khẳng định kết quả chưa được xác minh.
- [ ] Lấy bớt nội dung không tự giải phóng chỗ thùng; thay đổi đơn vị chứa hoặc đích có bằng chứng và kiểm sức chứa lại.
- [ ] Liên kết từ tồn tới đơn–kiện–vận đơn–lần giao/POD/COD truy được nhưng không sao chép một trạng thái để đóng mọi nghĩa vụ.

## 8. Ghi nhớ khi chốt yêu cầu đưa vào vị trí

Quyết định tốt phải trả lời được bốn câu: **vì sao đơn vị hàng đủ điều kiện ở đây, vì sao chọn chỗ này trong các chỗ hợp lệ, ai đang giữ và bằng chứng nào cho thấy đã đặt xong**. Hình học, sức chứa và bảo quản là các điều kiện cần kiểm; tần suất là căn cứ xếp ưu tiên sau đó, không phải quyền vượt giới hạn.

Hãy giữ rõ kế hoạch với sự việc, giữ chỗ với thực chiếm, lượng sản phẩm với chỗ vật chứa và kết quả lưu trữ với giao nhận/đối soát tiền. Khi dữ liệu trùng, muộn hoặc thiếu kết nối, các ranh giới này giúp kho vừa tìm được hàng, vừa không cấp quá chỗ hoặc tạo ra kết quả nghiệp vụ giả.

## Tài liệu tham khảo

1. [Microsoft Learn — Location stocking limits](https://learn.microsoft.com/en-us/dynamics365/supply-chain/warehousing/location-stocking-limits): tra cứu phạm vi giới hạn theo sản phẩm/quy cách/đơn vị và ví dụ xét công việc đang mở khi tính phần sức chứa còn lại; không lấy giới hạn minh họa của tài liệu làm tải kệ thực tế.
2. [Microsoft Learn — Control warehouse work by using work templates and location directives](https://learn.microsoft.com/en-us/dynamics365/supply-chain/warehousing/control-warehouse-location-directives): đối chiếu việc tách công việc kho, phạm vi quy tắc và quyết định vị trí lấy/đặt; bài học không yêu cầu cấu hình phần mềm này.
3. [GS1 — EPCIS and CBV Linked Data Model: ObjectEvent](https://ref.gs1.org/epcis/ObjectEvent): tra cứu đối tượng, địa điểm, thời điểm sự việc và thời điểm ghi nhận khi thiết kế nhật ký; các quy tắc giữ chỗ, chấp nhận và COD trong bài là mô hình nghiệp vụ giả định riêng.
