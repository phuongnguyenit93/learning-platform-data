# Xử lý tồn đang nhận, tồn đang chuyển và hàng đã giao nhưng chưa đối soát

> **Trọng tâm bài học:** Phân biệt nguồn dự kiến, lượng thực nhận, hàng nội bộ đang đi và hàng đã giao để xác định đúng phần còn được cam kết bán. **Nguyên tắc cốt lõi:** Mỗi phần số lượng chỉ có một vị trí hoặc chặng hiệu lực; đối soát tiền không thay bằng chứng nhận hàng, chất lượng hoặc quyền giữ nguồn.

## Mục tiêu học tập

- Phân loại hàng đang nhận, điều chuyển nội bộ, giao khách và trả về theo nguồn, chặng và bằng chứng hiệu lực.
- Tính số vật lý, lượng đạt bán và khả dụng sau nhận từng phần, xuất chuyển, nhận thiếu và kiểm tra hàng trả.
- Thiết kế cầu nối không đếm trùng giữa nguồn dự kiến, hàng đang đi và lượng đã nhận tại kho.
- Đối chiếu riêng giao hàng, thu hộ, chuyển tiền và hoàn từng phần mà không sửa sai số tồn để ép khớp tiền.
- Viết tiêu chí nghiệm thu cho thông báo lặp, chênh lệch điều chuyển, tranh món cuối và thay đổi nguồn tương lai.

## 1. Bắt đầu từ câu hỏi “được hứa bán bao nhiêu, từ nguồn nào?”

Một nhà bán có thể đồng thời nhìn thấy ba thông tin: nhà cung cấp đã gửi hàng, kho nguồn đã xuất một lô điều chuyển và hãng vận chuyển báo đã giao đơn cho khách. Cả ba đều nói đến hàng đang di chuyển, nhưng không mang cùng ý nghĩa đối với số lượng có thể nhận đơn mới.

- Hàng nhà cung cấp hứa giao chưa chắc đã được kho nhận đủ hoặc đạt chất lượng để bán.
- Hàng chuyển giữa hai kho không phải một lô hàng mới của toàn hệ thống. Nếu cả kho nguồn, phần đang chuyển và kho đích cùng tính nó là khả dụng, cùng một chiếc sẽ được hứa bán nhiều lần.
- Hàng đã giao khách không trở lại kho chỉ vì chưa có bảng đối soát vận chuyển hoặc tiền thu hộ chưa về tài khoản.

Vì vậy, phân tích nghiệp vụ không nên bắt đầu bằng việc thêm một nhãn `IN_TRANSIT` vào mọi nơi. Cần trả lời bốn câu hỏi: **đang nói về đơn vị hàng nào; hàng thuộc chặng nào; bằng chứng nào xác nhận biến động; sự thật đó cho phép cam kết gì với khách mua mới?**

Bài này tập trung vào các điểm nối giữa đặt hàng, giữ tồn, nhận hàng, điều chuyển, giao nhận và trả hàng. Hạch toán kế toán, điều khoản chuyển quyền sở hữu và quy trình mua hàng chi tiết nằm ngoài phạm vi; nếu chúng tác động số tồn được dùng để cam kết, phải chỉ rõ giả định thay vì suy ra từ một trạng thái vận chuyển.

Các số liệu dưới đây là dữ kiện học tập giả định. Một doanh nghiệp có thể có chính sách nhận đơn từ hàng sắp về, nhưng phải mô hình hóa riêng nguồn hàng, ngày hứa và rủi ro; không gọi hàng dự kiến là hàng đang có sẵn trong kho.

## 2. Tách các chiều thông tin trước khi cộng số tồn

### 2.1. Một nhãn không trả lời hết vị trí, quyền và chất lượng

Cụm “đang nhận” có thể được dùng cho một lịch giao chưa đến cổng kho, xe đã đến nhưng chưa kiểm đếm, hoặc hàng đã kiểm đếm và đang chờ kiểm tra chất lượng. Cụm “đang chuyển” có thể là điều chuyển nội bộ, giao đi cho khách hay hàng khách gửi trả. Không nên cộng các bản ghi này chỉ vì chúng có chữ “hàng”.

| Chiều cần phân biệt | Câu hỏi nghiệp vụ | Ví dụ |
| :--- | :--- | :--- |
| Danh tính nguồn | Đây là phần số lượng của dòng nguồn nào? | Dòng nhận nhà cung cấp IN-51, dòng điều chuyển TR-31 |
| Vị trí và chặng | Hàng đang ở kho, đang đi giữa hai kho hay đã giao khách? | A → B khác A → khách C |
| Bằng chứng | Đã có quyết định hay sự kiện thực tế nào? | Cho phép xuất, xác nhận xuất, kiểm đếm nhận, xác nhận giao |
| Chất lượng | Phần thực nhận có đủ điều kiện bán không? | Bốn chiếc nhận, ba đạt và một cách ly |
| Cam kết | Phần này đã dành cho yêu cầu nào? | Giữ hai áo cho một đơn đã chấp nhận |
| Quyền và phạm vi quản lý | Phần này có thuộc nguồn được phép cấp cho kênh bán không? | Kho ký gửi không tự thuộc nguồn bán online |
| Thời gian | Số lượng có thể sử dụng ngay hay tại một ngày dự kiến? | Có sẵn hôm nay khác dự kiến sử dụng thứ Sáu |
| Tiền và chứng từ | Còn khoản thu, hoàn hoặc bảng đối soát nào chưa xong? | Đã giao nhưng tiền COD chưa được chuyển về |

Quyền sở hữu pháp lý và người đang giữ hàng là hai chiều khác nhau. Bài không kết luận rằng mọi hàng trên xe đều đã thuộc nhà bán. Với hàng mua từ nhà cung cấp, cần đọc hợp đồng để xác định quyền liên quan; với khả năng nhận đơn giao ngay, vẫn phải kiểm tra bằng chứng tiếp nhận, chất lượng và khả năng thực hiện của nguồn.

### 2.2. Phân biệt số vật lý trong kho và số có thể cam kết ngay

Trong một phạm vi mã hàng–kho–mốc thời gian đã thống nhất, có thể dùng quy ước:

```text
Tồn vật lý trong kho = lượng đạt bán + lượng không được bán
Khả dụng nhận đơn ngay = max(0, lượng đạt bán − giữ chỗ hiệu lực − mức bảo vệ)
```

Công thức chỉ đúng khi:

1. Giữ chỗ chưa bị trừ sẵn trong trường “lượng đạt bán”. Nếu hệ thống đã trả số ròng thì không trừ giữ lần hai.
2. Các phần chất lượng không chồng lấn. Một chiếc chờ kiểm tra không đồng thời nằm trong lượng đạt bán.
3. Mức bảo vệ là phần riêng theo chính sách đã công bố, chưa nằm trong một khoản giữ khác.
4. Phạm vi kho, kênh, đơn vị tính và thời điểm nhất quán.
5. Hàng đang chuyển nội bộ và hàng dự kiến nhận không được trộn vào lượng đang có sẵn tại kho.

Nếu biểu thức trước khi chặn âm nhỏ hơn 0, phải hiển thị một cảnh báo thiếu nguồn hoặc vượt cam kết. Giá trị `max(0, lượng đạt bán − giữ chỗ hiệu lực − mức bảo vệ)` giúp không nhận thêm đơn, không có nghĩa sai lệch đã biến mất.

### 2.3. Tồn toàn mạng phải có ranh giới đếm riêng

Để kiểm soát hàng điều chuyển, có thể theo dõi một phạm vi quản lý rộng hơn:

```text
Lượng nội bộ cần giải trình
= tồn vật lý ở các kho trong phạm vi
+ hàng điều chuyển nội bộ đã xuất nhưng chưa nhận hoặc chưa xử lý chênh lệch
```

Đây là chỉ tiêu kiểm soát luồng hàng nội bộ của ca, **không phải khả dụng bán ngay** và không tự là số liệu tài sản kế toán. Hàng đã xuất cho khách được theo dõi bằng hồ sơ thực hiện riêng, không nằm trong phạm vi hai thành phần này. Nếu một doanh nghiệp dùng phạm vi tài sản rộng hơn, phải đặt tên và cầu nối rõ ràng; không cộng hai báo cáo có ranh giới khác nhau.

## 3. Xử lý hàng đang nhận từ nhà cung cấp

### 3.1. Đi qua các cổng bằng chứng thay vì nhìn một trạng thái chung

| Mốc nghiệp vụ | Đã chứng minh | Chưa chứng minh | Ảnh hưởng mặc định đến khả dụng giao ngay |
| :--- | :--- | :--- | :--- |
| Nhà cung cấp xác nhận sẽ giao | Có một nguồn dự kiến theo lịch | Hàng đã đến và đạt bán | Không tăng |
| Nhận thông báo gửi hàng | Một lô được thông báo đang đi | Số lượng thực nhận và chất lượng | Không tăng |
| Xe đến hoặc đăng ký cổng | Chuyến hàng đã đến điểm tiếp nhận | Toàn bộ kiện đã kiểm đếm, nhập kho | Không tăng |
| Kiểm đếm và xác nhận nhận | Có lượng thực nhận theo chứng từ | Mọi đơn vị đều đủ điều kiện bán | Tăng vật lý; khả dụng tùy phân loại |
| Kiểm tra, phân loại | Phần đạt và phần bị giữ chất lượng | Hàng đã được cấp cho đơn cụ thể | Chỉ phần đạt mới tham gia nguồn bán |
| Cho phép sử dụng nguồn | Hàng thuộc nguồn được cấp cho kênh/kho đích | Không còn ràng buộc khác | Cập nhật theo giữ chỗ và mức bảo vệ |

Một số nhà bán cho phép nhận và xác nhận đạt bán trong cùng một thao tác. Điều này không sai nếu người nhận có quyền, kiểm tra đã thực hiện và chứng từ lưu đủ. Sai là biến việc “có một sự kiện nhận” thành bằng chứng đạt bán cho mọi đơn vị mà không có quy tắc.

### 3.2. Nhận từng phần phải giữ được phần còn thiếu

Giả sử dự kiến nhận 10 chiếc, thực tế nhận 7 chiếc, trong đó 6 đạt và 1 cách ly:

- Lượng đã nhận vật lý: 7.
- Lượng đã nhận đạt bán: 6.
- Lượng đang giữ chất lượng: 1.
- Lượng chưa nhận theo cam kết nguồn: 3, nếu nhà cung cấp vẫn còn nghĩa vụ giao phần đó.

Không chuyển cả dòng nguồn thành “đã nhận đủ” chỉ vì đã có một phiếu nhận. Cũng không tính 10 dự kiến cộng 7 đã nhận thành nguồn 17. Một phần đã chuyển từ dự kiến sang thực nhận, không phải được sinh thêm.

Nếu nhà cung cấp xác nhận không giao 3 chiếc còn lại, cần đóng hoặc điều chỉnh phần chưa giao theo thẩm quyền. Nếu 1 chiếc cách ly bị trả nhà cung cấp, đó là biến động riêng có chứng từ; không xóa phiếu nhận 7 để giả như chưa từng nhận chiếc lỗi.

### 3.3. Nhận thừa, sai mã và sai đơn vị không được ép cân bằng

Các quyết định phải được đặc tả trước:

- **Nhận thừa:** được tiếp nhận có điều kiện, từ chối hay giữ chờ xác nhận? Lượng thừa có được bán ngay không?
- **Sai mã:** có được thay thế theo thỏa thuận không, hay phải giữ ở đối tượng ngoại lệ để tránh nhập nhầm SKU bán?
- **Khác đơn vị:** một thùng gồm 12 chai cần quy đổi bằng phiên bản quy cách nào? Nhận hai thùng không có nghĩa tăng hai chai.
- **Thiếu nhãn lô hoặc hạn dùng:** được bán cho kênh nào, có phải giữ đến khi bổ sung chứng cứ không?
- **Nhận lặp thông báo:** cùng một lần nhận 7 chiếc không được tăng thêm 7 khi hệ thống kho gửi lại.

Dòng nguồn dự kiến, dòng nhận thực tế và quyết định chất lượng nên liên kết được nhưng không thay thế nhau. Nhờ vậy người phân tích trả lời được cả “sắp có bao nhiêu” và “đã có bao nhiêu đủ điều kiện cấp”.

## 4. Xử lý hàng đang chuyển giữa các kho

### 4.1. Xuất ở nguồn và nhận ở đích là hai sự kiện khác nhau

Luồng điều chuyển tối thiểu:

```mermaid
flowchart TD
    A["Đề nghị điều chuyển và phạm vi lượng"] --> B["Giữ nguồn nếu chính sách yêu cầu"]
    B --> C["Chốt xuất và tất toán giữ đúng lượng"]
    C --> D["Giảm vật lý nguồn, theo dõi chặng nội bộ"]
    D --> E["Đích kiểm đếm lượng thực nhận"]
    E --> F{"Còn lượng chưa có kết luận?"}
    F -- "Có" --> G["Giữ lượng chờ giải trình, không tăng kho giả"]
    G --> H["Xác minh nhận bổ sung, hoàn nguồn hoặc tổn thất"]
    H --> I["Chốt kết luận cho đúng phần lượng"]
    F -- "Không" --> J["Đối chiếu đủ lượng đã xuất"]
    I --> J
    E --> K{"Phần thực nhận đạt bán?"}
    K -- "Không" --> L["Giữ chất lượng, chưa tăng nguồn bán"]
    K -- "Có" --> M["Tính khả dụng sau giữ và mức bảo vệ"]
    J --> N["Lưu cầu nối chứng từ và chống áp dụng lặp"]
    L --> N
    M --> N
```

Sơ đồ tách hai việc: giải trình đủ lượng xuất và xác định phần nhận được phép bán. Nhánh kết luận mất chỉ đóng phần đang đi có căn cứ, không đi thẳng sang nhánh tăng nguồn bán; lượng thực nhận chưa đạt vẫn có thể tồn tại ở kho dù hồ sơ vận chuyển đã khép lại.

Ở thời điểm xác nhận xuất ba chiếc từ A sang B:

- Tồn vật lý A giảm ba.
- Lượng điều chuyển đang đi tăng ba.
- Tồn vật lý B chưa tăng nếu B chưa nhận.
- Khoản giữ tại A cho chính điều chuyển được tất toán đúng ba đã xuất, nếu trước đó có giữ.

Không trừ ba ở A nhưng vẫn giữ nguyên khoản giữ ba cho cùng lượng đã rời kho, vì sẽ giảm khả dụng hai lần. Ngược lại, nếu chỉ gỡ giữ mà chưa ghi giảm vật lý, hàng đã đi có thể tạm hiện lại như được bán tại A. Cần xác định kết quả nghiệp vụ nhất quán ở điểm chốt, không để cửa sổ trạng thái trung gian trở thành nguồn cam kết mới.

### 4.2. Nhận một phần không làm biến mất phần chưa rõ

TR-31 có ba chiếc đã xuất, B nhận hai. Cần lưu tối thiểu:

| Chỉ tiêu | Số lượng |
| :--- | ---: |
| Xuất hiệu lực lũy kế từ A | 3 |
| Nhận hiệu lực lũy kế ở B | 2 |
| Phần đang đi hoặc đang chờ xử lý chênh lệch | 1 |

Với một chặng đơn giản, không có hoàn về nguồn và không có đơn vị dư chưa xác định, có thể đối chiếu:

```text
Đã xuất = đã nhận tại đích + đang đi/chờ xử lý + tổn thất đã xác nhận
```

Nếu có hoàn về nguồn, phần hoàn đã được nguồn nhận phải được đưa vào một thành phần không chồng lấn. Không vừa đếm nó là còn đang đi A → B vừa là hàng nguồn đã nhận lại. Nếu có nhiều chặng qua điểm trung chuyển, phải theo dõi từng chặng và vị trí duy nhất của cùng phần số lượng, không cộng “đang đi” của chặng cũ với chặng mới sau bàn giao.

Một chiếc còn thiếu chỉ được rời khỏi chỉ tiêu đang đi sau một kết luận có căn cứ: nhận bổ sung, trả về đã nhận, xác nhận mất hoặc điều chỉnh sai chứng từ. Nhãn “phiếu đã đóng” không thay được kết luận về chiếc đó.

### 4.3. Tránh hứa bán một nguồn hai lần

Tại kho A, hàng đã dành cho điều chuyển có thể đã không còn cấp cho đơn mới. Tại kho B, cùng lượng đó có thể xuất hiện trong lịch hàng sắp về. Muốn cho phép nhận đơn trước khi hàng đến, phải quyết định:

1. Đơn mới giữ quyền trên lượng điều chuyển nào và ngày nào?
2. Quyền đó liên hệ với giữ nguồn ở A như thế nào, để không tạo hai quyền bán độc lập?
3. Nếu chuyển chậm, thiếu hoặc sai chất lượng, ai chọn đổi nguồn, đổi ngày, tách giao hay hủy?
4. Khách đã chấp nhận ngày giao dự kiến và điều kiện nào?
5. Khi B nhận thực tế, chuyển quyền từ nguồn tương lai sang tồn kho ra sao để không tạo lại một khoản giữ thứ hai?

Bài dùng mặc định thận trọng: chỉ hàng nhận đạt tại kho trong phạm vi mới tăng khả dụng giao ngay. Chính sách nhận trước được trình bày thành nhánh riêng, không lén cộng hàng trên đường vào công thức hiện tại.

## 5. Phân biệt chặng giao khách, chặng trả và đối soát

### 5.1. Sau xuất kho, theo dõi thực hiện chứ không giữ nó là hàng có sẵn

Một chiếc xuất cho đơn khách không còn ở kệ để nhận đơn khác. Tuy nhiên, “đã xuất” không đồng nghĩa “khách đã nhận”. Các trạng thái cần giải thích gồm:

- Đã bàn giao cho hãng vận chuyển.
- Đang giao hoặc giao lại.
- Giao thành công có bằng chứng.
- Giao không thành công, còn trên đường.
- Đang hoàn về nhà bán.
- Nhà bán đã nhận hoàn và đang kiểm tra.

Không dùng một trường “tồn đang chuyển” để vừa theo dõi ba chiếc nội bộ A → B, vừa theo dõi một chiếc đang giao cho khách mà không có loại chặng, nguồn và đích. Hai nguồn có điều kiện kết thúc và cách tham gia khả dụng khác nhau.

### 5.2. “Chưa đối soát” phải chỉ rõ đang đối soát điều gì

| Việc chưa đối soát | Sự thật có thể đã biết | Điều không được tự suy ra |
| :--- | :--- | :--- |
| Chưa xác nhận đủ chứng từ giao | Hãng báo giao thành công | Chắc chắn có tiền thu thành công hoặc hàng quay về |
| Chưa đối soát cước vận chuyển | Kiện đã giao và chi phí đang kiểm tra | Phải mở lại tồn đã xuất hoặc sửa phí khách đã chốt |
| Chưa đối soát COD | Có hoặc chưa có bằng chứng đã thu hộ | Tự ghi tiền về tài khoản nhà bán hoặc hoàn tiền chưa thu |
| Chưa nhận tiền chuyển về | Khoản thu hộ được xác nhận, tiền còn đang chuyển | Đơn chưa từng giao hoặc hàng được phép bán tiếp |
| Chưa xử lý chênh lệch hàng | Dòng nhận/phiếu xuất lệch một chiếc | Dùng một khoản tiền bù để tăng tồn vật lý |

“Đã giao nhưng chưa đối soát” không phải một loại tồn mới để cộng vào khả dụng. Nó là một tổ hợp thông tin thực hiện–chứng từ–tài chính cần theo dõi nghĩa vụ. Nếu kết quả giao còn bị tranh chấp, thể hiện mức tin cậy hoặc hồ sơ xác minh riêng; không tự nhập lại hàng vì chưa đủ chứng từ.

### 5.3. Giao thất bại và trả hàng chỉ tăng nguồn sau bằng chứng phù hợp

- Hãng báo giao thất bại: hàng có thể vẫn nằm trên xe, khả dụng ở kho không tăng.
- Hãng khởi tạo hoàn: mới có một chặng trả, kho chưa chứng minh đã có hàng.
- Kho nhận một kiện hoàn: ghi nhận thực nhận theo mã hàng và lượng; không mặc định lượng đặt ban đầu đều có trong kiện.
- Kiểm tra cho thấy một chiếc đạt, một chiếc lỗi: tách phần đạt bán và phần cách ly.
- Duyệt hoàn tiền cho khách: tác động tiền theo quyền lợi, không thay thế kết quả chất lượng của hàng.

Có tình huống được hoàn tiền không cần khách gửi trả hoặc hàng lỗi vẫn được hoàn. Những nhánh đó không được tạo một phiếu nhập hàng tưởng tượng để ép luồng tiền khớp luồng kho.

## 6. Bảng tác động theo sự kiện và bằng chứng

Bảng sau là mẫu thảo luận cho mô hình chỉ bán ngay từ nguồn đã nhận đạt. Dấu “không đổi” nói về tác động của riêng sự kiện đang xét, không phủ nhận một sự kiện khác có thể xảy ra đồng thời.

| Sự kiện được chốt | Vật lý tại kho | Nguồn đang đi/dự kiến | Giữ chỗ | Khả dụng nhận ngay | Căn cứ bắt buộc |
| :--- | :--- | :--- | :--- | :--- | :--- |
| Nhà cung cấp báo sắp gửi | Không đổi | Tăng/cập nhật dự kiến, không phải thực nhận | Không tự đổi | Không tăng | Dòng nguồn và lịch mới |
| Xác nhận nhận đạt ba chiếc | Tăng ba đạt bán | Giảm ba chưa nhận tương ứng | Theo quyền đã gắn nếu có | Tăng tối đa ba | Phiếu nhận, dòng nguồn, phân loại |
| Nhận một chiếc cách ly | Tăng một không được bán | Giảm phần chưa nhận | Không tự cấp mới | Không tăng | Thực nhận và lý do cách ly |
| Xuất điều chuyển ba chiếc | Nguồn giảm ba | Nội bộ đang đi tăng ba | Gỡ đúng giữ cho điều chuyển đã xuất | Giảm hoặc giữ nguyên tùy đã giữ trước | Xác nhận xuất cùng phần số lượng |
| Đích nhận hai chiếc đạt | Đích tăng hai | Nội bộ đang đi giảm hai | Chuyển liên kết nếu đã cam kết trước | Tăng theo phần chưa bị cam kết | Nhận đúng chặng và dòng nguồn |
| Xuất hai chiếc đã giữ cho khách | Giảm hai | Hồ sơ giao khách tăng hai đã xuất | Giữ của phần đó giảm hai | Không đổi nếu giữ đã trừ đúng | Lượng xuất không vượt quyền hiệu lực |
| Hãng xác nhận giao thành công | Không đổi | Cập nhật hồ sơ giao khách | Không tạo lại giữ | Không đổi | Kiện, dòng, lượng và bằng chứng |
| Chốt bảng đối soát COD | Không đổi | Không đổi nguồn hàng | Không đổi | Không đổi | Giao dịch thu hộ và khoản chuyển tiền |
| Kho nhận hàng trả chờ kiểm tra | Tăng phần chờ kiểm tra | Giảm chặng trả tương ứng | Không tự giữ | Không tăng | Lượng thực nhận và nguồn trả |
| Kiểm tra đạt bán lại | Chuyển lớp chất lượng, tổng vật lý không đổi | Không đổi | Áp dụng quyền đang tồn tại nếu có | Tăng phần được giải phóng | Quyết định chất lượng đúng lượng |
| Xác nhận mất một chiếc đang điều chuyển | Không đổi tại các kho | Nội bộ đang đi giảm một | Xử lý cam kết liên quan riêng | Không tăng | Kết luận chênh lệch có thẩm quyền |

Khi hệ thống nguồn gửi sự kiện lặp, cần nhận diện tác động đã áp dụng, không chỉ nhận diện mỗi bản tin. Hai bản tin khác mã nhưng cùng phiếu nhận hiệu lực không được tăng kho hai lần. Ngược lại, hai lần nhận thật cùng số lượng trên một dòng nguồn không được gộp vì nhìn giống nhau; phải có danh tính từng lần nhận.

## 7. Ví dụ hoàn chỉnh: nhận thiếu, điều chuyển thiếu và giao chưa đối soát

### 7.1. Dữ kiện, phạm vi và chính sách

Nhà bán quản lý hai kho A và B. Hai mã hàng của đơn bán là áo T và bình M. Đơn vị là chiếc, số tiền là đồng; không có thuế cộng thêm trong ca.

Ban đầu:

| Mã hàng | Kho A đạt bán | Kho B đạt bán | Cách ly | Giữ chỗ | Mức bảo vệ |
| :--- | ---: | ---: | ---: | ---: | :--- |
| T | 8 | 4 | 0 | 0 | 1 chiếc tại A |
| M | 2 | 1 | 0 | 0 | 0 |

Chính sách ca:

1. Khả dụng bán ngay chỉ lấy hàng đạt tại A và B, trừ giữ hiệu lực và mức bảo vệ. Không nhận trước từ hàng đang đi.
2. Mức bảo vệ một áo tại A là số riêng, không trùng giữ chỗ. Các mốc trong ca đều còn đủ hàng đạt tại A để duy trì mức này.
3. IN-51 dự kiến nhận sáu áo T từ nhà cung cấp tại A. Chưa có thực nhận tại mốc ban đầu.
4. TR-31 điều chuyển ba áo T từ A sang B; ca bắt đầu theo dõi từ lúc xuất thật, không có khoản giữ điều chuyển tồn tại trước đó.
5. Đơn O-215 xác nhận hai áo T, đơn giá 300.000, và một bình M, đơn giá 200.000. Giảm đã chốt là 80.000, phân bổ 60.000 cho hai áo và 20.000 cho bình; đây là phân bổ được cho trước, không tính lại bằng tỷ lệ tùy ý.
6. Tiền hàng sau giảm là 540.000 + 180.000 = 720.000; phí giao một lần 30.000; tổng thu bằng thẻ thành công là 750.000. Phí không nhân đôi khi tách hai kiện.
7. Trả một áo được hoàn 270.000 theo phân bổ gốc, không hoàn phí giao, không thu hồi thêm ưu đãi của hàng khách giữ. Hàng trả chỉ bán lại sau kiểm tra đạt.

Không có dữ kiện chung bắt buộc khác. Các mốc dưới đây là diễn biến của riêng ca này, không cộng với bài tập cuối bài.

### 7.2. Diễn tiến hàng hóa

- **T0:** Mới có lịch IN-51. Sáu áo dự kiến không làm tăng 12 áo tại kho.
- **T1:** A xuất ba áo theo TR-31. A còn năm; B vẫn bốn; ba chiếc nằm trong luồng điều chuyển nội bộ.
- **T2:** O-215 được chấp nhận, giữ tại A hai áo và một bình. Yêu cầu xác nhận mua được gửi lại nhưng vẫn trả cùng O-215, không thêm giữ.
- **T3:** IN-51 được nhận bốn áo tại A, ba đạt và một cách ly. Hai áo còn thiếu vẫn là dự kiến chưa nhận; không tự coi đã hủy hoặc đã về.
- **T4:** B nhận hai trong ba áo của TR-31 và cả hai đạt bán. Một áo còn trong chênh lệch đang xác minh; chưa tăng B cho chiếc đó.
- **T5:** A xuất đủ hàng của O-215 qua P1 gồm một áo và một bình, P2 gồm một áo. Khoản giữ của đúng lượng đã xuất được tất toán; không để áo đã rời kho hiện lại như hàng tự do.
- **T6:** Hãng báo hai kiện đã giao thành công. Bảng đối soát cước chưa chốt; riêng khoản thu thẻ đã thành công từ trước. Không có biến động tồn tại A/B ở mốc này.
- **T7:** Khách trả một áo nguồn P2, kho A thực nhận một chiếc và đưa vào chờ kiểm tra. Không tăng nguồn bán ngay.
- **T8:** Kiểm tra xác nhận áo khách trả đạt bán. Chuyển đúng một chiếc từ chờ kiểm tra sang đạt bán; hoàn 270.000 cho khách theo quyền đã duyệt và nguồn thu thẻ.
- **T9:** Điều tra TR-31 kết luận một chiếc mất trên chặng nội bộ. Xóa nghĩa vụ đang đi của đúng chiếc bằng bản ghi tổn thất; không giảm A lần nữa, không tăng B để đóng phiếu cho đẹp.

### 7.3. Sổ đối chiếu áo T

Cột “đạt tại kho” không bao gồm hàng điều chuyển đang đi. Cột “vật lý tại kho” bao gồm cả phần cách ly/chờ kiểm tra. Hai cột không được cộng với nhau.

| Mốc | Vật lý A | Vật lý B | Nội bộ đang đi/chờ xử lý | Đạt tại kho | Không được bán tại kho | Giữ bán hiệu lực | Bảo vệ | Khả dụng bán ngay |
| :--- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| T0: lịch nhận sáu chiếc | 8 | 4 | 0 | 12 | 0 | 0 | 1 | 11 |
| T1: xuất TR-31 ba chiếc | 5 | 4 | 3 | 9 | 0 | 0 | 1 | 8 |
| T2: giữ O-215 hai áo | 5 | 4 | 3 | 9 | 0 | 2 | 1 | 6 |
| T3: nhận ba đạt, một cách ly | 9 | 4 | 3 | 12 | 1 | 2 | 1 | 9 |
| T4: B nhận hai của TR-31 | 9 | 6 | 1 | 14 | 1 | 2 | 1 | 11 |
| T5: xuất hai áo cho khách | 7 | 6 | 1 | 12 | 1 | 0 | 1 | 11 |
| T6: giao, chưa chốt cước | 7 | 6 | 1 | 12 | 1 | 0 | 1 | 11 |
| T7: nhận trả một, chờ kiểm tra | 8 | 6 | 1 | 12 | 2 | 0 | 1 | 11 |
| T8: áo trả đạt bán | 8 | 6 | 1 | 13 | 1 | 0 | 1 | 12 |
| T9: kết luận mất một TR-31 | 8 | 6 | 0 | 13 | 1 | 0 | 1 | 12 |

Một số kiểm tra quan trọng:

- T3: vật lý tại kho bằng 9 + 4 = 13, trong đó 12 đạt và 1 cách ly. Sáu dự kiến không được cộng thêm lên 19.
- T4: 15 chiếc tại kho cộng 1 đang đi bằng 16 chiếc thuộc phạm vi hàng nội bộ cần giải trình. Số 16 không phải khả dụng; còn chất lượng, giữ chỗ và mức bảo vệ.
- T5: xuất hai áo đã giữ làm cả lượng đạt và giữ giảm hai, nên khả dụng vẫn 11. Nếu khả dụng tăng lên 13 vì chỉ xóa giữ mà quên giảm vật lý thì đã sai.
- T7: nhận một áo trả làm vật lý tăng một nhưng nguồn đạt chưa tăng, nên khả dụng vẫn 11.
- T8: phân loại đạt làm khả dụng tăng một mà tổng vật lý không đổi.
- T9: chiếc mất vốn không nằm trong nguồn bán ngay, nên kết luận mất không làm khả dụng tăng hoặc giảm. Nếu có đơn tương lai đã gắn với chiếc đó theo chính sách khác, phải xử lý cam kết riêng.

Cầu nối tổng lượng áo ở cuối ca:

```text
Ban đầu ở hai kho                         12
+ thực nhận từ nhà cung cấp                4
− xuất cho khách                          2
+ khách trả, đã thực nhận                  1
− mất trên điều chuyển                    1
= tồn vật lý cuối ở hai kho               14
```

Điều chuyển A → B không xuất hiện như tăng hoặc giảm tổng trong cầu nối, vì đó chỉ là dịch chuyển trong cùng phạm vi. Hai áo IN-51 chưa nhận vẫn là nguồn dự kiến; không có trong 14. Một áo nhà cung cấp bị cách ly vẫn nằm trong 14 nhưng không thuộc 13 áo đạt bán.

Đối với bình M: ban đầu có ba ở hai kho, giữ một tại A, xuất một cho O-215; cuối còn một ở A và một ở B. Không có trả bình hoặc điều chuyển bình trong ca. Không cần điều chỉnh số bình chỉ vì một áo được trả.

### 7.4. Nối với hồ sơ giao và tiền mà không trộn sổ

| Đối tượng | Kết quả cuối ca | Bằng chứng hoặc phép đối chiếu |
| :--- | :--- | :--- |
| IN-51 | Nhận 4/6: ba đạt, một cách ly; còn hai chưa nhận | Dòng nhận thực tế và quyết định chất lượng |
| TR-31 | Xuất ba, B nhận hai, tổn thất một | 3 = 2 + 1, không còn đang đi |
| O-215 | Đã giao hai áo và một bình, sau đó nhận trả một áo | P1/P2 và dòng trả trỏ P2 |
| Khách còn giữ | Một áo giá thực trả 270.000 và một bình 180.000 | Không dùng giá hiện tại để tính lại |
| Thu và hoàn | Thu 750.000, hoàn 270.000, ròng 480.000 | 270.000 + 180.000 + 30.000 = 480.000 |
| Đối soát cước | Có thể còn mở | Không tăng lại tồn, không tự sửa phí khách 30.000 |
| Tồn cuối | 14 áo tại kho: 13 đạt, một cách ly; khả dụng 12 | Mức bảo vệ còn một, không còn giữ O-215 |

Nếu một thông báo hoàn thành công 270.000 đến ba lần cho cùng giao dịch, tổng đã hoàn vẫn 270.000. Nếu một thông báo nhận hàng trả một chiếc đến hai lần cho cùng phiếu hiệu lực, vật lý A vẫn tám áo, không phải chín. Phải bảo vệ từng sổ; “chỉ có một đơn” không đủ chứng minh hàng và tiền không bị cộng lặp.

### 7.5. Nhánh COD độc lập của chính hồ sơ giao

Giả sử thay phương thức thẻ trong ca bằng COD, còn giá và hàng giữ nguyên. Đây là **nhánh thay thế**, không cộng thêm 750.000 vào khoản thu thẻ của ca chính.

- Khi hãng báo giao, có thể đã xác nhận giao hàng nhưng chưa có bằng chứng thu hộ đáng tin cậy. Trạng thái hàng có thể đã giao, trạng thái tiền vẫn chờ xác minh thu hộ.
- Nếu hãng xác nhận thu hộ 750.000 nhưng chưa chuyển tiền, cần theo dõi tiền thu hộ chờ chuyển theo hợp đồng. Không ghi tiền tài khoản nhà bán đã tăng 750.000.
- Nếu khoản thu hộ được đối soát đúng, sau đó hoàn một áo 270.000, cần chỉ rõ nhà bán hay đối tác thực hiện hoàn, nguồn nào chi và cách đóng nghĩa vụ để không hoàn hai lần.
- Trong mọi trường hợp trên, hàng đã giao không được tự đưa lại vào khả dụng. Chỉ áo thực nhận trả và kiểm tra đạt mới tham gia nguồn bán.

Tách nguồn bằng chứng tiền giúp tránh hai lỗi đối nghịch: báo khách đã trả dù chưa xác minh được thu hộ, hoặc ghi một khoản hoàn giả cho đơn chưa hề thu. Cả hai lỗi đều không được “chữa” bằng cách sửa tồn kho.

### 7.6. Bản bàn giao và lý do chọn thiết kế

Đầu ra hoàn chỉnh của ca không chỉ là tổng 14 áo. Có thể bàn giao bộ quy tắc cùng bảng nghiệm thu dưới đây để kho, sản phẩm và tài chính kiểm tra cùng một hồ sơ:

| Quyết định hoặc tác động | Phạm vi và đầu ra cần giữ | Điều kiện nghiệm thu |
| :--- | :--- | :--- |
| Nhận IN-51 | Một lần nhận 4 áo: 3 đạt, 1 cách ly; nguồn còn thiếu 2 | Gửi lại chứng từ không tăng lần hai, không đóng phần thiếu bằng nhãn chung |
| Kết thúc TR-31 | Xuất 3, B nhận 2, tổn thất có phê duyệt 1 | Lượng nhận cộng tổn thất bằng lượng xuất; không giảm A thêm ở T9 |
| Thực hiện O-215 | Hai áo và một bình ở đúng P1/P2; xuất tất toán giữ tương ứng | Lịch sử giao không giảm khi nhận trả; phí khách vẫn 30.000 |
| Nhận trả từ P2 | Một áo tại A: chờ kiểm tra rồi đạt bán | Vật lý tăng ở T7, khả dụng chỉ tăng ở T8; hai mốc không tạo hai chiếc |
| Hoàn quyền của một áo | Một nghĩa vụ 270.000 liên kết dòng gốc, một khoản hoàn thành công | Thu ròng 480.000, thông báo cùng giao dịch đến lại không tăng hoàn |
| Kết quả tồn và nghĩa vụ còn mở | A có 8 áo, B có 6; 13 đạt, 1 cách ly, bảo vệ 1, khả dụng 12 | Hai áo chưa nhận và đối soát cước còn mở được trình bày riêng, không cộng vào nguồn sẵn |

Bốn lựa chọn thiết kế làm cho đầu ra này giải thích được:

1. **Giữ dòng dự kiến và các lần nhận riêng:** IN-51 có thể nhận thiếu hoặc nhận nhiều đợt. Chỉ sửa một số “đang nhận” sẽ làm mất căn cứ của bốn áo đã về và hai áo còn được trông đợi.
2. **Dùng cầu nối xuất–nhận–kết luận:** TR-31 không sinh hàng cho toàn mạng. Giữ một phần chờ giải trình cho phép phát hiện chiếc mất thay vì tăng B cho đủ rồi che chênh lệch bằng điều chỉnh sau.
3. **Tách thực nhận khỏi quyết định chất lượng:** áo trả tồn tại vật lý ngay khi kho nhận, nhưng chưa thể cấp cho đơn mới. Cách tách này giữ đúng cả trách nhiệm giữ hàng lẫn lời hứa bán, không buộc giả một lần nhận thứ hai khi kiểm tra đạt.
4. **Đối chiếu hàng và tiền bằng liên kết chứ không bằng cùng một trạng thái:** nhận áo, hoàn 270.000 và chốt cước là ba tác động khác nhau. Chúng nối được về O-215 nhưng không có quyền tự thay thế bằng chứng của nhau.

**Nhánh ngoại lệ của chính ca:** nếu ở T8 áo khách trả bị kết luận không đạt thay vì đạt, vật lý cuối vẫn 14, nhưng chỉ 12 áo đạt và 2 không được bán; khả dụng là 12 − 1 = 11. Theo giả định hoàn giá thực trả đã nêu, nghĩa vụ hoàn vẫn 270.000 khi khách đủ điều kiện; không ép áo thành đạt để thực hiện tiền hoàn. Nhánh này thay kết quả kiểm tra T8 của ca chính, không cộng thêm một áo trả hoặc một khoản hoàn khác. Khi kết luận mất TR-31 đến sau, chỉ đóng một phần đang đi như cũ.

## 8. Nếu nhận đơn từ nguồn đang về, cần một hợp đồng cam kết riêng

Không phải mọi mô hình thương mại điện tử đều chỉ bán hàng có sẵn. Đặt trước, giao thẳng hoặc cấp từ điều chuyển sắp đến có thể hợp lệ. Tuy nhiên, trường “sắp về 20” không tự cho biết còn 20 để hứa bán.

Một bản xác định nguồn tương lai phải có:

| Nội dung | Điều phải trả lời |
| :--- | :--- |
| Nguồn cụ thể | Lịch nhận nào, dòng nào, mã nào, nguồn có cùng quyền bán không? |
| Cửa thời gian | Ngày có thể dùng, thời gian kiểm tra, đóng gói và giao phù hợp cam kết khách |
| Độ chắc chắn | Xác nhận từ nguồn, phần đang tranh chấp và giới hạn chính sách |
| Nghĩa vụ đã có | Đơn hoặc mức bảo vệ nào đã sử dụng nguồn trước đó? |
| Cấp phát | Giữ quyền trên nguồn dự kiến theo cơ chế nào để không bán trùng? |
| Chuyển nguồn | Khi nhận thật, quyền chuyển sang nguồn thực tế không nhân đôi |
| Ngoại lệ | Thiếu, chậm, hỏng thì ưu tiên ai; có cần khách chấp nhận lại ngày/giá không? |
| Tính nhất quán | Một lượng đã nhận không tiếp tục nằm trong cả “sắp về” và “đã có” để cấp mới |

Ví dụ riêng: lịch chắc chắn về 10 áo thứ Sáu, đã cam kết 7 cho các đơn giao sau thứ Sáu và giữ bảo vệ 1 theo chính sách nguồn. Trong mô hình cho nhận trước, còn tối đa 2 quyền bổ sung trên **nguồn đó** nếu mọi điều kiện khác đạt. Con số này không biến thành hai áo giao ngay thứ Tư. Nếu lịch giảm xuống 8, dư địa mới bằng 0 và phải kiểm tra cam kết trước, không cứ hiển thị “còn hàng” vì 8 lớn hơn 0.

Trong đa kho, cần đánh giá khả năng phục vụ đích khách. Tổng có 2 tại một kho xa không chứng minh có 2 tại kho được phép xử lý hoặc đủ thời gian chuyển đến. Nếu đơn cần giao cùng kiện nhưng nguồn nằm ở nhiều kho, phải lựa chọn tách giao, chuyển kho hoặc từ chối theo chính sách, không lấy một tổng số để che thiếu khả năng thực hiện.

## 9. Sự kiện đến muộn, gửi lại và cạnh tranh

### 9.1. Danh tính tác động không bằng danh tính thông báo

Cần gắn thay đổi tồn với một chứng từ và phần số lượng hiệu lực. Một mô hình phân tích tối thiểu có thể yêu cầu:

- Loại nghiệp vụ: nhận nhà cung cấp, xuất điều chuyển, nhận điều chuyển, xuất khách, nhận trả, đổi chất lượng hoặc điều chỉnh chênh lệch.
- Chứng từ nguồn, dòng, lần thực hiện và phạm vi mã–kho–lô khi cần.
- Lượng và đơn vị đã chuẩn hóa.
- Liên kết với tác động gốc khi là đảo hoặc đính chính.
- Trạng thái xác minh và quyết định có hiệu lực.
- Người hoặc hệ thống có thẩm quyền, mốc xảy ra và mốc tiếp nhận.

Cùng một phiếu nhận gửi lại không tạo thêm hàng. Một lần nhận mới của phần chưa giao là tác động mới dù số lượng và SKU giống lần trước. Một bản tin sửa sai phải theo luồng điều chỉnh có liên kết, không âm thầm sửa lịch sử để người dùng không biết số đã thay đổi.

### 9.2. Đến muộn không có nghĩa được bỏ qua sự thật

Ví dụ B đã kiểm đếm nhận hai chiếc nhưng thông báo “xe xuất ba” từ A đến sau. Nếu hệ thống chưa có đủ quan hệ nguồn, cần giữ chờ ghép hoặc đối soát theo hợp đồng; không tăng ba đang đi rồi bỏ qua hai đã nhận. Khi có đủ bằng chứng, vị trí hiện tại phải phản ánh hai tại B, một chưa kết luận.

Nếu bản tin giao thất bại cũ đến sau xác nhận giao thành công đã được xác minh, không tự chuyển toàn kiện thành “hoàn kho”. Nếu có một đính chính hợp lệ rằng xác nhận giao thành công sai, phải mở hồ sơ điều chỉnh, xem lại bằng chứng thực tế và các nghĩa vụ liên quan; không dùng quy tắc “bản tin cũ luôn bỏ” để chặn sửa sai có căn cứ.

### 9.3. Cạnh tranh chiếc cuối sau khi nhận đạt

Ca độc lập: một áo vừa hoàn tất kiểm tra đạt, không có giữ cũ hoặc mức bảo vệ. Hai khách A và B cùng xác nhận mua chiếc cuối.

Yêu cầu nghiệp vụ phải đảm bảo:

1. Chỉ một quyền giữ hiệu lực trên chiếc đó tại điểm quyết định, không phải cả hai cùng đọc “còn 1” rồi đều được chấp nhận.
2. Khách thắng gửi lại cùng lần xác nhận không giữ thêm một chiếc nữa.
3. Khách không giữ được hàng có kết quả rõ: không được chấp nhận, hoặc chờ theo chính sách được công bố; không hứa giao ngay.
4. Nếu tiền của khách không thắng đến muộn, phải theo dõi để hoàn/hủy quyền thu theo đúng bằng chứng, không lấy lại hàng đã giữ hợp lệ cho người thắng.
5. Đối chiếu riêng giữ tồn, đơn và tiền; một nhãn “lỗi thanh toán” không chứng minh chưa từng có khoản thu.

Đây là yêu cầu nghiệm thu ở ranh giới tác động, không phải chỉ một kiểm tra hiển thị số tồn trên trang sản phẩm.

## 10. Màn hình và bản đặc tả cần bàn giao

### 10.1. Đừng để người dùng tự suy từ một con số

Một màn hình kiểm tra nguồn phục vụ đơn nên cho biết tối thiểu:

- Mã hàng, kho hoặc tập kho đang xem, đơn vị và thời điểm số liệu.
- Đạt bán tại kho, giữ hiệu lực, mức bảo vệ, khả dụng nhận ngay.
- Hàng dự kiến nhận: lượng còn chưa nhận, ngày dự kiến và trạng thái tin cậy.
- Điều chuyển nội bộ: lượng đã xuất, đã nhận, còn đang đi/chờ xử lý, nguồn và đích.
- Phần không được bán và lý do; không gộp vào “hết hàng” khiến không ai biết đang chờ kiểm tra.
- Phần giao khách/chặng trả và nguồn chứng từ, nhưng không cộng vào nguồn có sẵn.
- Cảnh báo dữ liệu quá cũ, chênh lệch hoặc thiếu bằng chứng đang chặn cam kết.

Người mua thường chỉ cần lựa chọn thực hiện có thể cam kết, như “giao từ ngày X” hoặc “chưa thể xác nhận”, không cần xem toàn bộ số tồn nội bộ và chi tiết điều tra. Nhân viên kho cần dữ kiện chứng từ hàng; nhân viên tài chính cần đối chiếu thu/hoàn và nghĩa vụ. Phân quyền theo nhiệm vụ, không đưa thông tin thẻ hoặc dữ liệu khách không cần thiết vào bản xuất kho.

### 10.2. Mẫu hợp đồng nghiệp vụ cho một chỉ tiêu

| Thuộc tính | Ví dụ mô tả |
| :--- | :--- |
| Tên | Khả dụng nhận đơn ngay áo T, A+B |
| Phạm vi | Hai kho được phép phục vụ kênh online, đơn vị chiếc |
| Nguồn vào | Lượng đạt bán sau các chứng từ hiệu lực |
| Khoản loại | Cách ly, dự kiến nhận, điều chuyển chưa nhận, hàng đã xuất khách |
| Khoản trừ | Giữ bán hiệu lực và bảo vệ không trùng |
| Cửa chốt | Kiểm tra lại tại lúc cấp quyền giữ, không chỉ lúc xem giỏ |
| Cập nhật | Theo sự kiện được nhận diện tác động và xác minh đúng nguồn |
| Ngoại lệ | Chênh lệch hoặc nguồn quá cũ thì chặn/tạm dừng theo chính sách cụ thể |
| Truy vết | Từ số tổng đến kho, chứng từ và phần lượng cấu thành |

Bản đặc tả không nhất thiết phải quy định thuật toán kỹ thuật. Nó phải nói rõ điều kiện đúng/sai và kết quả cần quan sát. Nhóm triển khai có thể lựa chọn cách thực hiện phù hợp nhưng không được thay ý nghĩa của chỉ tiêu.

## 11. Tiêu chí nghiệm thu theo bằng chứng

Dưới đây là các ca có thể chuyển thành kịch bản kiểm thử. Mỗi ca phải chuẩn bị số đầu, chứng từ và thứ tự nhận sự kiện; không chỉ bấm đổi một nhãn.

1. **Dự kiến chưa nhận:** Cho trước IN-51 còn sáu áo chưa nhận, khi cập nhật lịch gửi, thì tồn vật lý A/B và khả dụng ngay không tăng; màn hình chỉ cập nhật nguồn dự kiến.
2. **Nhận từng phần:** Cho trước dự kiến sáu, khi thực nhận bốn gồm ba đạt và một cách ly, thì tăng vật lý bốn, đạt bán ba và còn chưa nhận hai.
3. **Chống nhận lặp:** Cho trước phiếu nhận bốn đã áp dụng, khi nhận lại cùng tác động qua bản tin khác, thì không tăng thêm vật lý hoặc giảm thêm phần chưa nhận.
4. **Xuất điều chuyển:** Cho trước A có tám, khi xuất ba sang B, thì A còn năm, nội bộ đang đi ba, B chưa tăng; tổng trong phạm vi kiểm soát vẫn 12 nếu B ban đầu bốn.
5. **Nhận thiếu:** Cho trước TR-31 xuất ba, khi B nhận hai, thì B chỉ tăng hai và còn một phải giải trình; không tự ghi nhận đủ ba để đóng phiếu.
6. **Không bán kép:** Cho trước ba đang điều chuyển không nhận trước trong ca, khi hai kho báo nguồn cho online, thì ba đó không đồng thời tham gia khả dụng ngay của A và B.
7. **Xuất hàng đã giữ:** Cho trước O-215 giữ hai áo, khi xuất đủ hai, thì giảm cả vật lý và giữ đúng hai; khả dụng không tự tăng hai.
8. **Giao chưa đối soát:** Cho trước hàng đã xuất và có bằng chứng giao, khi bảng đối soát cước chưa chốt, thì không tăng lại tồn hoặc gỡ lịch sử xuất.
9. **COD tách giao và tiền:** Cho trước chỉ có bằng chứng giao, khi chưa có bằng chứng thu hộ, thì không báo tiền đã về; nguồn hàng vẫn không quay lại khả dụng.
10. **Hoàn về chưa nhận:** Cho trước hãng khởi tạo hoàn kiện, khi kho chưa nhận, thì lượng đó ở chặng trả, không ở nguồn đạt bán tại kho.
11. **Nhận trả chờ kiểm tra:** Cho trước một áo P2 được nhận thực tế, khi đưa vào chờ kiểm tra, thì vật lý tăng một và khả dụng chưa tăng.
12. **Chất lượng đạt:** Cho trước áo trả chờ kiểm tra, khi quyết định đạt có hiệu lực, thì chuyển lớp đúng một, tổng vật lý không đổi và khả dụng tăng một nếu không có giữ/bảo vệ bổ sung.
13. **Quyền hoàn đúng giá:** Cho trước phân bổ O-215 đã chốt, khi duyệt hoàn một áo, thì số tiền là 270.000; việc kho đang cách ly không tự đổi tiền thành giá niêm yết 300.000.
14. **Tổn thất có căn cứ:** Cho trước một áo còn treo TR-31, khi kết luận mất, thì giảm đúng phần đang đi, không giảm A lần thứ hai hoặc tăng B giả.
15. **Chiếc cuối và gửi lại:** Cho trước còn đúng một quyền cấp, khi hai khách tranh mua và người thắng gửi lại, thì chỉ có một giữ hiệu lực, một tác động đơn theo lần mua và không thu/hoàn trùng.
16. **Đính chính không xóa lịch sử:** Cho trước một chứng từ nhận sai được điều chỉnh có thẩm quyền, khi áp dụng bản sửa, thì xem được bản gốc, lý do, lượng điều chỉnh và ảnh hưởng cam kết; không chỉ thấy số tổng đã đổi.

## Lỗi thường gặp và cách sửa

| Cách làm sai | Hệ quả thực tế | Cách sửa cụ thể |
| :--- | :--- | :--- |
| Cộng lịch nhà cung cấp vào tồn sẵn | Nhận đơn giao ngay từ hàng chưa về hoặc chưa đạt | Tách dự kiến, thực nhận và đạt bán; chỉ nhận trước theo chính sách riêng |
| Cộng toàn dòng nhận dù chỉ một phần đạt | Bán hàng lỗi hoặc chưa kiểm tra | Phân loại lượng đạt/không bán trên từng phần thực nhận |
| Giữ nguyên nguồn A sau khi xuất TR-31 | Một chiếc được cấp lại ở kho đã hết hàng | Chốt giảm vật lý và tất toán giữ liên quan đúng lượng xuất |
| Cộng đang đi vào cả A và B | Tồn toàn mạng phình dù không có hàng mới | Theo dõi một vị trí/chặng hiệu lực, cầu nối xuất–nhận riêng |
| Đóng điều chuyển khi B nhận hai trên ba | Chiếc thiếu không còn ai chịu trách nhiệm | Giữ một lượng chờ giải trình đến khi có kết luận |
| Gỡ giữ cho khách nhưng quên giảm vật lý lúc xuất | Khả dụng tăng giả ngay sau giao hàng | Kiểm tra kết quả đồng thời của hai thành phần và bất biến |
| Hãng báo giao thất bại là nhập lại | Bán lại hàng vẫn ở trên xe | Chỉ tăng vật lý theo nhận thực tế, bán theo chất lượng đạt |
| Chưa đối soát là “hàng còn của mình nên còn bán được” | Nhầm quyền tiền với khả năng lấy hàng giao đơn mới | Tách phạm vi pháp lý, thực hiện và nguồn có thể cấp |
| Nhận trả là tăng ngay hàng đạt | Hàng hỏng quay lại nguồn bán | Giữ trạng thái chất lượng và chỉ giải phóng theo kiểm tra |
| Chống lặp bằng mã bản tin duy nhất | Hai bản tin khác mã cùng phiếu làm tăng hai lần | Nhận diện tác động nghiệp vụ, chứng từ và phần lượng |
| Hết hạn giữ được dùng để kết luận tiền thất bại | Bỏ sót khoản thu muộn hoặc thu thừa | Đối chiếu tiền riêng, có luồng hoàn/hủy quyền thu theo chứng cứ |
| Dùng giá hiện tại tính hoàn để khớp tồn | Khách mất hoặc nhận thừa quyền lợi | Giữ phân bổ giá lúc chốt và liên kết dòng trả với dòng gốc |

## Bài thực hành

Mỗi bài sau là một ca riêng. Không lấy số đầu hoặc số dư của O-215 để cộng thêm.

### Bài 1. Nhận từng phần nhưng nguồn bán không bằng số thực nhận

Kho X đang có 5 áo đạt bán, giữ hiệu lực 2 và mức bảo vệ 1. Một lịch nhà cung cấp hứa giao 8 áo. Kho nhận lần thứ nhất 5 áo, trong đó 4 đạt, 1 cách ly; phần còn thiếu vẫn sẽ giao. Không có giữ mới trong lúc nhận. Chỉ bán ngay từ hàng đạt đã nhận.

Yêu cầu:

1. Tính khả dụng trước và sau lần nhận.
2. Xác định vật lý, lượng đạt, cách ly và chưa nhận sau sự kiện.
3. Nêu kết quả nếu cùng phiếu nhận 5 được gửi lại; phân biệt với một phiếu mới nhận thêm 3 thật.

<details>
<summary>Tự đối chiếu bài 1</summary>

Trước nhận: khả dụng là 5 − 2 − 1 = 2. Sau nhận: vật lý là 10, gồm 9 đạt và 1 cách ly; khả dụng là 9 − 2 − 1 = 6. Lượng dự kiến chưa nhận là 8 − 5 = 3.

Phiếu cũ gửi lại không làm thay đổi các số trên. Nếu có phiếu mới thực nhận ba và cả ba đạt, vật lý tăng lên 13, đạt 12, cách ly vẫn 1, chưa nhận về 0 và khả dụng thành 9. Lịch nguồn không được giữ nguyên 8 để cộng tiếp với 13 đang ở kho.

</details>

### Bài 2. Điều chuyển có thiếu và nhận trả về nguồn

Kho A có 10 bình đạt, kho B có 2 bình đạt; không giữ hoặc bảo vệ. A xuất 4 sang B. B nhận 3 đạt. Chiếc còn lại được hãng xác nhận đang hoàn về A, nhưng A chưa nhận. Sau đó A nhận đúng chiếc này, kiểm tra và xác nhận đạt. Không có bán ra.

Yêu cầu:

1. Lập số vật lý A, vật lý B và lượng đang đi ở ba mốc: ngay sau xuất; sau B nhận 3; sau A nhận hoàn đạt.
2. Có được cộng chiếc đang hoàn vào khả dụng của A trước thực nhận không?
3. Viết phép đối chiếu bốn chiếc đã xuất mà không đếm trùng chiếc về nguồn.

<details>
<summary>Tự đối chiếu bài 2</summary>

| Mốc | A | B | Đang đi/chưa nhận | Khả dụng tại các kho |
| :--- | ---: | ---: | ---: | ---: |
| Sau xuất 4 | 6 | 2 | 4 | 8 |
| B nhận 3 | 6 | 5 | 1 | 11 |
| A nhận hoàn và đạt | 7 | 5 | 0 | 12 |

Chiếc đang hoàn chưa được A nhận không tăng khả dụng tại A. Có thể theo dõi nó trên chặng hoàn của TR gốc; khi chuyển chặng phải hết lượng đang đi ở chặng trước, không giữ hai bản ghi cùng đại diện một chiếc.

Cuối ca: 4 xuất = 3 đích đã nhận + 1 nguồn đã nhận hoàn. Không còn đang đi hoặc tổn thất. Tổng 12 chiếc được bảo toàn vì không có hàng mới hoặc bán ra. Việc A tăng lại 1 có căn cứ nhận thật, không phải chỉ dựa vào thông báo “đã khởi tạo hoàn”.

</details>

### Bài 3. Đã giao, chưa chuyển tiền COD và một phần hàng trả

Đơn R-503 gồm 2 hộp, giá 250.000 mỗi hộp, giảm 40.000 chia đều, phí giao 20.000 không hoàn. Tổng COD là 480.000. Kho đã xuất hai hộp; hãng có bằng chứng giao đủ và xác nhận thu hộ 480.000, nhưng chưa chuyển tiền cho nhà bán. Khách được duyệt trả một hộp; kho thực nhận một hộp lỗi, giữ cách ly và không bán lại. Chính sách cho hoàn giá thực trả của hộp lỗi; nhà bán thực hiện khoản hoàn sau xác minh thu hộ, đối tác không hoàn riêng. Không có khoản hoàn cũ.

Yêu cầu:

1. Tính quyền hoàn và số ròng sau khi khoản hoàn thành công.
2. Nêu tác động tồn khi giao chưa đối soát và khi nhận hộp lỗi.
3. Phân biệt “đã thu hộ”, “tiền nhà bán đã nhận” và “đã hoàn cho khách”.
4. Nếu thông báo nhận hộp lỗi và thông báo hoàn tiền đều đến lại, kết quả phải thế nào?

<details>
<summary>Tự đối chiếu bài 3</summary>

Mỗi hộp thực trả 250.000 − 20.000 = 230.000. Quyền hoàn một hộp là 230.000. Thu hộ thành công 480.000 trừ hoàn thành công 230.000 cho kết quả ròng theo các giao dịch với khách là 250.000, tương ứng một hộp giữ 230.000 cộng phí 20.000. Đây không tự là số dư tài khoản ngân hàng nhà bán, vì tiền chuyển về còn là nghĩa vụ riêng.

Giao chưa chốt đối soát không tăng tồn. Nhận lại hộp lỗi tăng vật lý một tại kho nhưng nằm trong cách ly, không tăng lượng đạt bán hoặc khả dụng. Hoàn tiền không cần biến hộp lỗi thành hàng đạt.

“Đã thu hộ” có bằng chứng hãng thu từ khách; “nhà bán đã nhận” cần giao dịch chuyển tiền/đối chiếu tương ứng; “đã hoàn” cần kết quả hoàn thực tế của nguồn được chỉ định. Theo dữ kiện, nhà bán có một nghĩa vụ hoàn 230.000; cần tránh cả nhà bán và hãng cùng trả. Bản tin lặp không tạo thêm một hộp nhận hoặc một khoản hoàn. Hai sổ phải cùng có khóa tác động và liên kết đúng nguồn.

</details>

### Bài 4. Thiết kế cam kết từ hàng sắp về khi lịch thay đổi

Kho K đang có 3 áo đạt; cả 3 đã giữ cho đơn giao hôm nay. Nguồn IN-604 dự kiến về 7 áo thứ Sáu, trong đó 5 đã cam kết cho các đơn giao từ thứ Bảy. Chính sách cho nhận trước từ đúng nguồn này, không có mức bảo vệ bổ sung, cần một ngày sau nhận để kiểm tra và đóng gói. Chiều thứ Năm, nguồn giảm từ 7 xuống 4; chưa có thực nhận. Một khách mới xin mua 2 áo giao thứ Bảy. Đồng thời, khách cũ gửi lại một lần xác nhận đã cam kết trên IN-604; không có ý định mua thêm.

Yêu cầu:

1. Tính dư địa nhận trước trước và sau thay đổi lịch; phân biệt với khả dụng ngay.
2. Có được chấp nhận khách mới ngay không? Cần xử lý gì với 5 cam kết cũ?
3. Nêu kết quả gửi lại của khách cũ và điều không được làm với giữ nguồn.
4. Viết ba tiêu chí Given–When–Then cho nhận thực tế sau này, thay đổi ngày và chống lặp.

<details>
<summary>Tự đối chiếu bài 4</summary>

Khả dụng ngay tại K là 0 vì ba áo đã giữ. Trước thay đổi, dư địa trên IN-604 là 7 − 5 = 2 cho mốc giao đáp ứng thời gian xử lý. Sau thay đổi, biểu thức 4 − 5 = −1 cho thấy thiếu nguồn cho cam kết cũ; dư địa nhận mới bằng 0, đồng thời phải hiển thị thiếu 1 chứ không coi chặn âm là đã giải quyết.

Không chấp nhận thêm hai áo theo ngày hứa đó chỉ dựa vào lịch cũ. Phải tìm nguồn thay thế đáp ứng thời gian và quyền bán, hoặc xử lý đổi ngày/tách/hủy với người có quyền và sự chấp thuận cần thiết của khách. Không tự lấy ba áo đã giữ giao hôm nay cho đơn tương lai rồi tuyên bố mọi bên đều còn hàng.

Bản gửi lại của khách cũ quay về cùng kết quả cam kết và tình hình hiện tại đúng quyền xem; không thêm giữ nguồn hoặc thêm một đơn. Nếu ngày hứa cần sửa, đó là một luồng điều chỉnh cam kết có thông báo phù hợp, không viết đè âm thầm.

Ba tiêu chí mẫu:

- **Given** đã giữ 5 quyền trên IN-604, **When** nhận thực tế 4 áo đạt và chuyển cấp phát, **Then** tổng quyền gắn nguồn dự kiến và thực tế không bị nhân đôi; thiếu 1 vẫn được giải trình, không tạo nguồn 4 + 4 cho cùng hàng.
- **Given** nguồn mới không đáp ứng ngày giao đã chốt, **When** có phương án đổi ngày, **Then** lưu phiên bản ngày, lý do, quyết định và chấp thuận cần thiết; không coi việc cập nhật lịch nhà cung cấp là khách đã đồng ý.
- **Given** cùng lần xác nhận của khách cũ đã có kết quả, **When** gửi lại sau thay đổi lịch, **Then** không tạo thêm đơn hoặc giữ; phản hồi phân biệt kết quả tạo đơn gốc với ngoại lệ nguồn hiện tại.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao cùng một lượng “sắp về” không được giữ nguyên để cộng với phần đã nhận của chính nguồn đó?
2. Hoàn tất nhận về mặt vận chuyển có đủ để kết luận toàn bộ lượng nhận được bán ngay không? Còn phải kiểm tra gì?
3. Khi kho đích nhận thiếu một chiếc, vì sao không được giảm lại kho nguồn để đóng phần chênh lệch?
4. “Đã thu hộ” khác “nhà bán đã nhận tiền” như thế nào, và khác biệt đó có cho phép bán lại hàng đã giao không?
5. Một món hàng trả được duyệt hoàn nhưng không đạt chất lượng bán lại có mâu thuẫn không? Vì sao?
6. Hai thông báo khác mã cùng xác nhận một lần nhận, còn hai lần nhận thật có cùng số lượng: cần phân biệt bằng dữ liệu nào?

<details>
<summary>Đáp án gợi ý câu hỏi tự kiểm tra 1–6</summary>

1. Phần thực nhận đã chuyển khỏi lượng chưa nhận, không phải nguồn mới cộng thêm vào toàn bộ lịch cũ. Cần giảm đúng phần dự kiến còn lại và chuyển các quyền đã gắn nếu có, nếu không cùng một chiếc sẽ bảo đảm hai cam kết độc lập.
2. Chưa đủ. Còn phải xác định lượng thực nhận, mã và đơn vị đúng, phân loại chất lượng, quyền sử dụng nguồn tại kho/kênh, giữ hiệu lực và mức bảo vệ. Một hồ sơ vận chuyển đóng không tự giải phóng hàng cách ly.
3. Kho nguồn đã giảm ở lúc xuất. Giảm lần nữa làm mất hai chiếc trên sổ trong khi chỉ có một chiếc cần xác minh; phải giữ phần chưa kết luận ở chặng liên quan đến khi nhận bổ sung, nhận hoàn, xác nhận tổn thất hoặc đính chính có thẩm quyền.
4. Đã thu hộ xác nhận giao dịch với khách, còn đã nhận tiền cần bằng chứng đối tác chuyển và nhà bán nhận theo phạm vi đối soát. Cả hai là sự thật tiền, không đưa hàng đã giao trở lại kệ hoặc cấp được cho một đơn khác.
5. Không nhất thiết mâu thuẫn. Quyền hoàn theo chính sách có thể được duyệt cho hàng lỗi, còn bán lại phụ thuộc chất lượng. Hai quyết định dùng căn cứ khác nhau; không được tạo một phiếu nhận giả hoặc đổi chất lượng để ép khớp tiền.
6. Cần danh tính chứng từ, dòng, lần thực hiện và phần lượng hiệu lực cùng quan hệ điều chỉnh. Mã thông báo chỉ nhận diện lần truyền; số lượng bằng nhau không chứng minh cùng tác động hoặc hai tác động khác nhau.

</details>

## Checklist nghiệm thu

- [ ] Mỗi con số tồn chỉ rõ mã hàng, đơn vị, kho hoặc tập kho, chặng và mốc hiệu lực.
- [ ] Lịch nhận IN-51 còn hai áo chưa nhận không bị cộng vào tồn vật lý cuối 14 áo.
- [ ] Nhận bốn áo gồm ba đạt và một cách ly chỉ tăng ba vào nguồn đạt bán, không mặc định bốn.
- [ ] TR-31 đối chiếu được xuất ba bằng nhận hai cộng tổn thất một, không còn lượng bị đếm hai vị trí.
- [ ] Nhận thiếu giữ lượng chờ giải trình; kết luận tổn thất không giảm kho nguồn lần thứ hai.
- [ ] Xuất phần đã giữ cho O-215 đồng thời tất toán đúng giữ liên quan và giảm vật lý, không tăng khả dụng giả.
- [ ] Giao thành công nhưng chưa chốt cước hoặc chuyển tiền COD không làm hàng quay lại nguồn bán.
- [ ] Nhận áo trả và kiểm tra chất lượng là hai bằng chứng riêng; chuyển chất lượng không tạo thêm thực nhận.
- [ ] Hoàn một áo dùng đúng 270.000 từ phân bổ gốc; trạng thái cách ly không tự đổi quyền hoàn hoặc giá đã chốt.
- [ ] Thử hai thông báo cùng tác động nhận/hoàn và xác nhận không tăng hàng hoặc tiền lần hai.
- [ ] Chính sách nhận trước nêu nguồn, ngày, quyền đã cam kết và cách chuyển quyền khi nhận thật mà không giữ kép.
- [ ] Chiếc cuối chỉ có một quyền giữ thắng; tiền đến muộn, đính chính và thiếu nguồn có kết quả xử lý truy vết được.

## 12. Cách chốt một yêu cầu mới mà không trộn hàng với tiền

Khi gặp một phát biểu như “hàng đang chuyển vẫn tính là tồn” hoặc “đã giao nhưng chưa đối soát nên chưa được giảm”, hãy yêu cầu mô tả bằng phạm vi và bằng chứng:

1. Đó là hàng mua vào, nội bộ, giao khách hay trả về?
2. Phần số lượng hiện ở đâu và lần biến động nào có hiệu lực?
3. Đang nói số vật lý, số nội bộ cần giải trình, số sẵn sàng bán hay số được hứa tại một ngày?
4. Khoản chưa xong là kiểm đếm, chất lượng, giao nhận, cước, thu hộ hay chuyển tiền?
5. Quyền giữ nào đang sử dụng cùng nguồn, và khi chuyển trạng thái có bị trừ hoặc cấp lại hai lần không?
6. Nếu kết quả đến lại, đến muộn hoặc bị đính chính, số hàng và số tiền nào phải giữ nguyên, số nào thay đổi có dấu vết?

Một đặc tả tốt cho phép truy từ lời hứa giao một chiếc về đúng nguồn có thể cấp, rồi đi theo chiếc đó qua xuất, nhận, giao và trả mà không biến một chặng thành một chiếc mới. Đối soát giúp phát hiện và giải quyết nghĩa vụ còn mở; nó không tạo lại hàng đã giao hoặc thay bằng chứng nhận thật. Giữ được ranh giới này, nhóm sản phẩm mới có thể đồng thời bảo vệ cam kết với khách, độ tin cậy của tồn khả dụng và tính đúng đắn của thu–hoàn.

## Tài liệu tham khảo

1. [Shopify Help Center — How inventory states work](https://help.shopify.com/en/manual/inventory-and-locations/fundamentals/inventory-states): Tra phân biệt On hand, Available, Committed, Unavailable và Incoming; dùng để đối chiếu tên chỉ tiêu, không mặc định số của nền tảng có cùng quy ước gộp/ròng với ca học.
2. [Shopify Help Center — Receiving and managing inventory transfers](https://help.shopify.com/en/manual/inventory-and-locations/inventory-transfers/receiving-and-managing-transfers): Tra nhận theo lượng, nhận một phần, kết quả chấp nhận/từ chối và đính chính điều chuyển; chính sách chất lượng, tổn thất và nghĩa vụ giải trình của bài vẫn phải được đặc tả riêng.
3. [Stripe — Refund and cancel payments](https://docs.stripe.com/refunds): Tra hoàn từng phần, giới hạn hoàn theo khoản thu và kết quả hoàn còn chờ; phân biệt kết quả tiền với quyền hoàn theo chính sách bán và trạng thái hàng. Không áp quy trình thẻ này để suy đoán đã thu hoặc chuyển tiền COD.
