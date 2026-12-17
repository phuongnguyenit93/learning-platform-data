# Sự khác nhau giữa mạng vận chuyển kiện và mạng vận chuyển hàng theo lô

> **Trọng tâm bài học:** Phân biệt mạng kiện và hàng theo lô qua đơn vị được quản lý, cách gom/tách và phạm vi bằng chứng bàn giao, không chỉ qua kích thước bao bì. **Nguyên tắc cốt lõi:** Kết quả của một kiện, pallet hoặc phần hàng chỉ được tổng hợp trong đúng phạm vi đã được xác nhận; nhận giữ, chấp nhận hàng và đối soát COD phải được theo dõi riêng.

## Mục tiêu học tập

- Phân biệt dịch vụ vận chuyển kiện, lô vận chuyển, lô sản xuất và đợt xử lý tại kho bằng đối tượng cùng điều kiện hoàn tất.
- Lập quan hệ giữa đơn hàng, vận đơn, kiện/thùng, pallet và lần giao để không mất dấu phần hàng khi gom hoặc tách.
- Xác định phạm vi kết luận được phép từ nhật ký quét, kiểm đếm, POD và biên bản bảo lưu.
- Tính riêng thực thu, nhận nộp, chênh lệch và COD chưa thu khi giao một phần hoặc đồng bộ trùng.
- Viết tiêu chí nghiệm thu cho hàng nhận có bảo lưu, đổi đơn vị chứa và sự kiện đến sai thứ tự.

Hai yêu cầu “gửi 120 thùng” có thể dẫn đến hai quy trình rất khác nhau. Một doanh nghiệp muốn 120 thùng đến 120 địa chỉ qua mạng chuyển phát; doanh nghiệp khác muốn ba pallet chứa 120 thùng đến một kho nhận theo lịch hẹn. Cùng số thùng không đồng nghĩa cùng cách nhận hàng, chia chọn, lập chuyến, bàn giao, tính kết quả hoặc giải quyết thiếu hỏng.

Điểm cần phân biệt không chỉ là hàng nhỏ hay hàng lớn. Đó là **đơn vị được mạng vận chuyển nhận quản lý, cách gom và chia hàng, cùng bằng chứng xác nhận đã hoàn thành phạm vi dịch vụ**. Bài học tập trung vào các khác biệt này để xây dựng yêu cầu nghiệp vụ, không đưa ra một ngưỡng khối lượng hay cách phân loại áp dụng cho mọi nhà vận chuyển.

## 1. Xác định “kiện”, “lô” và mạng đang nói đến

### 1.1. Mạng vận chuyển kiện

Trong bài này, mạng vận chuyển kiện là mô hình tổ chức nhận, phân hướng, trung chuyển và giao các đơn vị đóng gói có định danh riêng, thường đến nhiều địa chỉ. Một kiện có thể được gom vào túi, lồng hoặc pallet để đi chặng chung, rồi tách ra để giao. Vì vậy, có pallet trong trung tâm chia chọn không làm một dịch vụ chuyển phát tự động biến thành dịch vụ vận chuyển hàng theo lô.

Đặc điểm cần kiểm tra tại doanh nghiệp:

- Kiện có mã riêng được dùng để tìm hành trình và xử lý ngoại lệ không?
- Mỗi kiện có thể đi chuyến khác, phát sinh lần giao khác hoặc nhận kết quả giao khác không?
- Cơ sở trung gian đang quyết định hướng đi theo mã kiện hay đang giữ nguyên một khối hàng đã được đặt chỗ?
- Dịch vụ kết thúc theo kiện, theo toàn bộ vận đơn hay theo một điều kiện tổng hợp đã thỏa thuận?

Không mặc định “một kiện bằng một đơn hàng” hoặc “một vận đơn chỉ có một kiện”. Quan hệ này phải lấy từ cấu trúc dịch vụ thực tế.

### 1.2. Mạng vận chuyển hàng theo lô

Trong bài này, **lô vận chuyển** là một nhóm hàng được quản lý chung cho một phạm vi vận chuyển đã thống nhất, ví dụ ba pallet từ kho xuất đến kho nhận. Lô có thể gồm nhiều đơn vị xếp dỡ, nhiều mặt hàng và nhiều mã lô sản xuất. Việc cùng nằm trong một lô vận chuyển không làm mất nhu cầu đếm hoặc truy vết từng phần hàng khi cần.

Dịch vụ hàng theo lô có thể vận hành qua mạng ghép hàng, trung tâm trung chuyển hoặc chuyến đi thẳng. Lô không nhất thiết chiếm nguyên xe; hàng ghép và hàng nguyên chuyến là những lựa chọn tổ chức năng lực khác nhau. Cũng không được suy rằng “theo lô” luôn có nghĩa giao doanh nghiệp, còn “theo kiện” luôn có nghĩa giao người tiêu dùng.

Cần tránh ba cách dùng từ “lô” bị trộn lẫn:

| Cách dùng | Đối tượng thực sự | Ví dụ | Điều không được suy ra |
|---|---|---|---|
| Lô sản xuất | Nhóm sản phẩm có thuộc tính truy xuất sản xuất | Các hộp mang cùng mã sản xuất `SX-26A` | Chúng luôn đi cùng một chuyến hoặc một người nhận |
| Lô vận chuyển trong dịch vụ | Nhóm hàng được tổ chức cho phạm vi vận chuyển | Ba pallet theo yêu cầu `YC-L02` đến kho B | Mỗi pallet mất định danh hoặc mọi phần hàng phải cùng kết quả |
| Đợt xử lý tại kho | Nhóm tác vụ được xử lý cùng thời điểm | Đợt xuất hàng buổi chiều gồm nhiều đơn | Các đơn thuộc cùng hợp đồng vận chuyển hoặc cùng chủ hàng |

Trong tài liệu quốc tế, *shipment*, *consignment* và *lot* không nên được dịch thành một từ duy nhất rồi dùng thay thế tùy ý. Nếu áp dụng GS1, có phân biệt nhóm logic phục vụ thương mại, nhóm phục vụ vận chuyển và đơn vị logistics vật lý. Nếu dùng mã nội bộ, vẫn cần định nghĩa rõ phạm vi mà mỗi mã đại diện. [Kiến trúc hệ thống GS1](https://ref.gs1.org/architecture/system-architecture/) là một nguồn đối chiếu về các loại định danh này, không phải yêu cầu bắt buộc mọi doanh nghiệp phải đổi hệ thống mã.

## 2. So sánh theo quyết định vận hành, không theo tên gọi

| Khía cạnh | Mạng vận chuyển kiện thường chú trọng | Vận chuyển hàng theo lô thường chú trọng | Câu hỏi cần chốt trong yêu cầu |
|---|---|---|---|
| Đơn vị xử lý | Kiện riêng có mã và hướng đi | Lô cùng các pallet, kiện hoặc đơn vị xếp dỡ cấu thành | Thiếu một phần thì theo dõi ở cấp nào? |
| Tiếp nhận | Điều kiện nhận từng kiện, nhãn, địa chỉ và dữ liệu dịch vụ | Bảng kê hàng, đơn vị tính, điều kiện xếp dỡ và năng lực nhận | Nhận bao bì bên ngoài hay đã kiểm đếm hàng bên trong? |
| Chia chọn | Đưa kiện đến nhánh mạng phù hợp | Gom lô, ghép chuyến, chia tải hoặc giữ nguyên nhóm đã đặt | Có được tách lô, đổi chuyến, đổi bên thực hiện không? |
| Năng lực | Khả năng qua điểm xử lý và tổ chức phát | Không gian, khối lượng, đặc tính xếp dỡ, lịch xe và lịch kho | Điều kiện nào làm hàng không được nhận lên chuyến? |
| Bàn giao | Danh sách kiện hoặc đơn vị chứa có quan hệ kiện con | Đơn vị xếp dỡ, số lượng, niêm phong, tình trạng và chứng từ lô | Bên nhận xác nhận chính xác phạm vi gì? |
| Giao cuối | Lần giao, người nhận, bằng chứng giao của phạm vi được phát | Lịch nhận, cửa kho, kiểm đếm, bảo lưu thiếu hỏng và xác nhận tiếp nhận | Dỡ khỏi xe đã được coi là giao thành công chưa? |
| Ngoại lệ | Sai địa chỉ, vắng người nhận, kiện sai hướng, thiếu kiện | Thiếu pallet, lệch số thùng, từ chối một phần, chờ dỡ hoặc đổi lịch | Ai ra quyết định và phần hàng còn lại đang do ai giữ? |
| Tiền thu hộ | Có thể gắn với kiện hoặc phân bổ phần giao theo dịch vụ | Có thể có hoặc không, tùy hợp đồng và quy trình dịch vụ | COD khác phí vận chuyển và công nợ bán hàng ra sao? |

Các cột trên là hướng phân tích, không phải ranh giới tuyệt đối. Một kiện lớn có thể được hãng nhận trong dịch vụ riêng; một lô có thể chứa ít hàng. Cần kiểm tra điều kiện dịch vụ và quy trình cụ thể thay vì đặt luật “trên X kg thì luôn là hàng lô”. Hướng dẫn của [DHL về hàng lớn và hình dạng đặc biệt](https://www.dhl.com/vn-en/home/dhl-for-your-business/shipping-challenges/heavy-large-or-unusually-shaped-item-shipping.html) cũng nêu rằng khả năng nhận qua dịch vụ kiện hay chuyển sang freight phụ thuộc khả năng phục vụ và nhu cầu xử lý.

## 3. Giữ đúng quan hệ đơn hàng, kiện, vận đơn và lần giao

Bốn đối tượng không đổi ý nghĩa chỉ vì mạng đổi mô hình:

- **Đơn hàng:** yêu cầu thương mại hoặc yêu cầu dịch vụ theo phạm vi doanh nghiệp đã định nghĩa. Cần nói rõ đó là đơn bán hàng hay đơn dịch vụ logistics.
- **Kiện:** một đơn vị đóng gói được nhận diện và xử lý trong mạng. Trong hàng lô còn có pallet và đơn vị xếp dỡ; không nên gọi tất cả là “một kiện” nếu cần phân biệt mức kiểm đếm.
- **Vận đơn:** hồ sơ hoặc chứng từ gắn với phạm vi dịch vụ vận chuyển. Quan hệ giữa vận đơn và đơn bán hàng phải được mô hình hóa, không suy từ số mã trên nhãn.
- **Lần giao:** một nỗ lực giao xác định đối tượng, người thực hiện, khoảng thời gian và kết quả. Việc gửi lại bản ghi của lần giao không tạo lần giao mới.

Thêm ba quan hệ cần có khi bài toán vận hành yêu cầu:

| Quan hệ | Dữ liệu cần giữ | Giá trị khi xử lý ngoại lệ |
|---|---|---|
| Đơn vị chứa — đơn vị con | Mã pallet/túi/lồng, danh sách con, hiệu lực từ khi nào đến khi nào | Biết một kiện có thực sự thuộc đơn vị chứa tại lúc bàn giao không |
| Lô — chặng/chuyến | Phạm vi hàng dự kiến và thực xếp trên từng chặng | Không kéo cả lô sang vị trí của một phần vừa đi trước |
| Hàng — chứng từ nhận | Phạm vi kiểm đếm, số lượng, đơn vị tính, bên xác nhận, bảo lưu | Không suy ký nhận ba pallet là đã kiểm đủ 120 thùng bên trong |

Mã pallet có thể đại diện một đơn vị logistics; mã lô vận chuyển có thể là nhóm logic chứa nhiều pallet. Hai mã trả lời hai câu hỏi khác nhau. Theo GS1, [đơn vị logistics](https://support.gs1.org/support/solutions/articles/43000734289-what-is-a-logistics-unit-and-how-is-it-identified-) có thể được nhận diện bằng SSCC; bài học dùng mã nội bộ minh họa, không coi mã nội bộ là SSCC hợp lệ.

Ví dụ: đơn bán hàng `DH-81` có 80 thùng, được đóng trên hai pallet `PL-A`, `PL-B`. Yêu cầu dịch vụ `YC-81` và vận đơn `VD-81` bao phủ hai pallet. Nếu `PL-A` đi trước, `PL-B` chờ bổ sung chứng từ, không được đổi cả `DH-81` thành “đã đến kho nhận”. Nếu kho nhận chỉ kiểm nguyên pallet có niêm phong, kết quả cần ghi là **đã nhận hai pallet theo phạm vi kiểm tra bên ngoài**, không phải **đã nghiệm thu đủ chất lượng 80 thùng**.

## 4. Gom hàng, chia hàng và giữ dấu vết bàn giao

### 4.1. Gom để vận chuyển không phải gộp mất danh tính

Trong mạng kiện, gom 50 kiện vào lồng giúp chuyển một nhóm hàng qua chặng chung. Trong hàng lô, ghép ba lô của ba chủ hàng lên một xe giúp sử dụng năng lực xe. Cả hai đều cần giữ quan hệ thành phần, nhưng điều kiện xác nhận có thể khác.

Các nghiệp vụ cần tách riêng:

1. **Lập kế hoạch gom:** dự định đưa hàng vào đơn vị chứa hoặc chuyến.
2. **Xác nhận thực gom:** đã đưa đúng hàng vào và ghi quan hệ thành phần.
3. **Bàn giao:** bên nhận chấp nhận phạm vi đã nêu với mức kiểm tra cụ thể.
4. **Mở/tách:** thay đổi quan hệ thành phần, ghi nơi, thời điểm, người thực hiện và lý do.
5. **Đối chiếu:** so phần dự kiến, phần bên giao báo và phần bên nhận thực nhận; mở sai lệch nếu không khớp.

Danh sách dự kiến có 50 kiện không chứng minh bên nhận đã nhận đủ 50 kiện. Ngược lại, chính sách có thể cho nhận một lồng còn nguyên niêm phong mà chưa quét từng kiện con. Khi đó hệ thống phải giữ **mức xác nhận theo lồng**, tình trạng niêm phong và căn cứ áp dụng, không diễn đạt sai thành kiểm đếm độc lập từng kiện.

### 4.2. Tách lô là quyết định có điều kiện

Một lô ba pallet có thể được phép chia chuyến vì giới hạn năng lực, nhưng cũng có thể phải giữ cùng nhau để đáp ứng lịch nhận hoặc yêu cầu người gửi. Không thiết kế thao tác “tách lô” chỉ vì giao diện có nút đó.

Bộ quy tắc cần trả lời:

- Ai có quyền cho tách và phải thông báo cho bên nào?
- Đơn vị nhỏ nhất được tách là pallet, thùng hay dòng hàng?
- Sau tách có giữ vận đơn gốc và tạo phạm vi chặng con, hay cấp chứng từ khác theo quy trình?
- Phần đi trước và phần đi sau được phân bổ số lượng, phí và nghĩa vụ tiền như thế nào?
- Người nhận có đồng ý nhận nhiều đợt không? Căn cứ hoàn thành toàn bộ lô là gì?

Không xóa quan hệ gốc rồi tạo hai lô độc lập không thể truy ngược. Lịch sử cần cho phép trả lời “hàng này thuộc yêu cầu nào, vì sao chia ra và mỗi phần hiện ở đâu”.

```mermaid
flowchart TD
    A["Yêu cầu dịch vụ và dữ liệu hàng"] --> B["Chọn phạm vi quản lý kiện hoặc lô"]
    B --> C["Xác nhận đơn vị vật lý và thành phần"]
    C --> D["Lập kế hoạch gom hoặc ghép chuyến"]
    D --> E["Xác nhận thực xếp và bàn giao"]
    E --> F["Tiếp nhận chặng tiếp theo"]
    F --> G["Tách theo phạm vi được cho phép"]
    G --> H["Giao và ghi bằng chứng theo phần hàng"]
    F --> I["Ngoại lệ thiếu hoặc hỏng"]
    I --> J["Xác minh và giao người quyết định"]
    H --> K["Đối chiếu hàng và nghĩa vụ tiền riêng"]
    J --> K
```

Sơ đồ không khẳng định mọi lô đều phải tách. Nút tách chỉ được thực hiện khi mô hình và quyết định nghiệp vụ cho phép; nếu không, hàng giữ nguyên phạm vi đến bước nhận cuối.

## 5. Đọc nhật ký quét theo phạm vi và bằng chứng

Nhật ký vận hành phải cho biết đã quan sát đối tượng nào, ở đâu, lúc nào và quan sát đó có ý nghĩa gì. Bản quét `PL-A` không giống bản quét một thùng bên trong; đọc mã cũng không tự động bằng chấp nhận trách nhiệm giữ hàng.

| Trường hoặc nội dung | Ví dụ | Vì sao cần |
|---|---|---|
| Mã sự kiện nguồn | `EV-1802` | Nhận biết bản gửi lại, không cộng số lượng lần nữa |
| Đối tượng và cấp đối tượng | Pallet `PL-A`, thùng `TH-018`, kiện `K-018` | Ngăn nhầm cấp quan sát với cấp kết luận |
| Hành động và kết quả | Kiểm đếm nhận 38/40 thùng, hai thùng bảo lưu | Phân biệt đọc mã, kiểm đếm và chấp nhận |
| Thời điểm xảy ra và tiếp nhận | Xảy ra tại kho, gửi lên sau khi có mạng | Không dùng thứ tự nhận dữ liệu thay thế trình tự nghiệp vụ |
| Nơi và bên thực hiện | Cửa kho, đơn vị nhận, nhân viên xác nhận | Xác định phạm vi bàn giao và đầu mối xác minh |
| Thành phần có hiệu lực | `PL-A` đang chứa danh sách thùng đã chốt | Không áp thành phần sau tái đóng gói cho quá khứ |
| Chứng từ và ngoại lệ | Bảng kê, POD, ảnh tình trạng, biên bản bảo lưu | Kiểm tra điều kiện được phép chuyển trạng thái |

**Quét trùng:** thiết bị mất mạng gửi lại cùng sự kiện thì phải nhận diện và ghi nhận một lần về mặt nghiệp vụ. Mã sự kiện trùng nhưng nội dung khác là xung đột cần xử lý, không lặng lẽ chọn bản mới nhất.

**Sai thứ tự:** sự kiện “đã xuất kho” xảy ra trước giao nhưng đến sau POD không được làm hàng quay lại trạng thái đang vận chuyển. Nếu thiếu căn cứ nối chuỗi, ghi dữ liệu đến muộn và mở xác minh; không bịa bàn giao trung gian để có hành trình đẹp.

**Mất kết nối:** lưu rõ xác nhận tại hiện trường và trạng thái đồng bộ. Máy chủ chưa nhận POD không đồng nghĩa thực địa chưa giao, nhưng cũng không cho phép đóng hồ sơ khi chưa có bằng chứng đạt quy tắc. Màn hình cần thể hiện “chờ đồng bộ/xác minh” thay vì ép người dùng chọn đã giao hoặc chưa giao thiếu căn cứ.

**Đổi đơn vị chứa:** khi mở pallet và chuyển thùng sang pallet khác, sự kiện đọc pallet cũ sau đó không được kéo những thùng đã tách sang cùng vị trí mới. Phải xét thành phần và hiệu lực của quan hệ tại thời điểm liên quan.

## 6. Khác biệt trong hoàn tất giao hàng và tiền thu hộ

### 6.1. Kết quả hàng cần có cấp chi tiết

Trong mạng kiện, một vận đơn nhiều kiện có thể đạt “giao một phần”. Trong hàng lô, một biên bản có thể xác nhận đã nhận ba pallet nhưng có bảo lưu thiếu hoặc hỏng một số thùng. Vì thế, trạng thái tổng không thể chỉ là một cờ `delivered` dùng cho mọi tình huống.

Cần lưu ít nhất các chiều liên quan đến dịch vụ:

- Đã bàn giao vật lý phần hàng nào, cho ai và theo chứng từ nào.
- Bên nhận đã kiểm ở mức nào: bao bì, số pallet, số thùng hay chi tiết sản phẩm.
- Phần nào được chấp nhận, phần nào bảo lưu, từ chối hoặc chờ quyết định.
- Ai đang giữ phần hàng ngoại lệ và cần làm gì tiếp theo.
- Điều kiện dịch vụ nào còn mở trước khi đóng kết quả vận chuyển.

Hàng đã được kho nhận giữ nhưng chưa chấp nhận thương mại không có nghĩa xe vẫn đang giữ hàng. Ngược lại, có chữ ký trên biên bản không có nghĩa mọi bảo lưu đã được giải quyết. Phải mô tả riêng nhận giữ, nghiệm thu và hoàn tất dịch vụ theo thỏa thuận.

### 6.2. COD không phải đặc tính bắt buộc của một mô hình mạng

Dịch vụ kiện có thể trả trước hoặc có thu hộ. Dịch vụ hàng lô cũng có thể thu hộ nếu được tổ chức và thỏa thuận; không được suy tự động có COD từ giá trị hàng trên hóa đơn. **Tiền hàng phải thu, tiền thu hộ thực tế, phí vận chuyển và công nợ bán hàng là các phạm vi khác nhau.**

Nếu cho giao một phần và thu theo phần, cần xác định cách phân bổ được duyệt trước. Không chia đều tổng COD theo số kiện hoặc số pallet nếu giá trị phần hàng khác nhau. Nếu không cho giao một phần thì khi khách muốn nhận bớt, phải đi qua quyết định thay đổi điều kiện; không để nhân viên tự thu một số tiền rồi tự đóng vận đơn.

Chuỗi tiền thường cần đối chiếu riêng:

| Mốc | Bằng chứng cần xét | Không được suy ra |
|---|---|---|
| Có nghĩa vụ thu theo phần giao | Chính sách, phạm vi hàng, số tiền được phê duyệt | Nhân viên đã thu thực tế |
| Ghi nhận thu tại lần giao | Phiếu hoặc giao dịch thu có tham chiếu đúng lần giao | Tiền đã nộp về đơn vị quản lý |
| Nhận nộp và đối chiếu | Bảng kê, xác nhận nhận tiền, chênh lệch | Chủ hàng đã được chuyển tiền |
| Thanh toán cho chủ hàng | Chứng từ thanh toán và kết quả đối soát | Các hồ sơ hàng thiếu hỏng tự được giải quyết |

Sai lệch tiền không được xử lý bằng cách sửa số kiện đã giao hoặc xóa POD hợp lệ. Hồ sơ giao nhận và hồ sơ chênh lệch tiền phải liên kết nhưng vẫn thể hiện đúng sự thật của từng dòng.

## 7. Ví dụ hoàn chỉnh: cùng chủ hàng nhưng hai mô hình dịch vụ

### 7.1. Dữ kiện và chính sách minh họa

Doanh nghiệp A có hai yêu cầu độc lập trong cùng ngày. Các mã, số lượng, khối lượng và chính sách trong tình huống là dữ liệu giả định phục vụ học tập, không phải điều kiện của một hãng cụ thể.

| Nội dung | Yêu cầu kiện `YC-K01` | Yêu cầu hàng lô `YC-L01` |
|---|---|---|
| Hàng | 12 kiện `K01` đến `K12`, mỗi kiện một bộ phụ kiện | 120 thùng, đóng trên `PL01`, `PL02`, `PL03`, mỗi pallet 40 thùng |
| Người nhận | 12 người nhận ở các địa chỉ riêng | Một kho B có lịch nhận đã xác nhận |
| Phạm vi dịch vụ | Mỗi kiện có vận đơn và kết quả giao riêng; cùng tham chiếu đợt gửi của A | Vận đơn `VD-L01` bao phủ ba pallet; phải lưu kết quả từng pallet và bảo lưu theo thùng |
| Tiền | COD mỗi kiện 200.000 đồng, không gồm phí vận chuyển | Không cung cấp COD; công nợ mua hàng do A và B giải quyết riêng |
| Quy tắc ngoại lệ | Kiện bị từ chối được hoàn theo phê duyệt của A; phải có xác nhận nhận hoàn | B có thể nhận giữ hàng kèm bảo lưu; hàng hỏng phải cách ly và đợi quyết định có tham chiếu |
| Căn cứ đóng | POD và kết quả tiền phù hợp; kiện hoàn có bằng chứng nhận hoàn | Xác nhận bàn giao và xử lý bảo lưu theo điều kiện dịch vụ; không đóng sạch chỉ nhờ quét pallet |

Hai yêu cầu không cộng chung số lượng: “12 kiện + 120 thùng” không phải 132 đối tượng cùng đơn vị nghiệp vụ. Cũng không ghép COD của yêu cầu kiện với giá trị hóa đơn hàng lô.

### 7.2. Diễn biến và đầu ra của mạng kiện

Sau nhận và chia chọn, 10 kiện `K01` đến `K10` giao thành công; mỗi lần giao có POD và khoản thu 200.000 đồng. Hai kiện `K11`, `K12` bị từ chối, chưa thu tiền; chủ hàng duyệt hoàn và sau đó ký nhận hoàn đủ hai kiện.

Thiết bị giao `K04` mất kết nối rồi gửi lại cùng sự kiện giao hai lần. Một bản ghi xuất phát đi giao `K04` đến máy chủ sau POD. Bảng kê nộp tiền của 10 kiện giao thành công được xác nhận nhận 1.980.000 đồng.

| Đối tượng | Kết quả vận hành cần ghi | Kết quả tiền cần ghi |
|---|---|---|
| `K01`–`K10` | Đã giao theo 10 phạm vi có POD hợp lệ | Tổng thu ghi nhận 10 × 200.000 = 2.000.000 đồng |
| `K04` | Chỉ một lần giao thành công liên quan đến sự kiện đang xét; không lùi vì sự kiện đến muộn | Chỉ một khoản thu 200.000 đồng cho lần giao đó |
| `K11`, `K12` | Đã nhận hoàn khi A có xác nhận; trước đó chỉ là đang hoàn | Thực thu 0 đồng; 400.000 đồng kế hoạch chưa thu không phải tiền đã thu bị thiếu |
| Đợt gửi `YC-K01` | Kết quả hỗn hợp 10 giao, 2 hoàn; không hiển thị giao đủ 12 | Phải đối chiếu 2.000.000 đồng, nhận nộp 1.980.000 đồng, chênh lệch thiếu 20.000 đồng cần xử lý |

Nếu số tiền trên bảng kê mới chỉ là nhân viên kê khai chưa được người nhận nộp xác nhận, chưa được coi 1.980.000 đồng là tiền đã nhận. Tình huống này đã nêu rõ có xác nhận nhận nộp để phép đối chiếu có căn cứ.

### 7.3. Diễn biến và đầu ra của hàng lô

Kho xuất kiểm đủ ba pallet, mỗi pallet có danh sách 40 thùng. Hàng được vận chuyển đến kho B đúng lịch. B dỡ và nhận giữ toàn bộ 120 thùng; kiểm đếm cho thấy hai thùng thuộc `PL03` bị móp. B chấp nhận thương mại 118 thùng và nhận giữ hai thùng còn lại tại khu cách ly để chờ quyết định, có biên bản bảo lưu `BL-03` được các bên xác nhận.

| Phạm vi | Kết quả cần giữ | Kết luận sai cần chặn |
|---|---|---|
| Nhận giữ tại B | B đã nhận giữ 3 pallet, 120 thùng, có chứng từ bàn giao | Hai thùng bị bảo lưu vẫn mặc nhiên nằm trên xe |
| Kiểm đếm và tình trạng | 118 thùng đạt điều kiện nhận, 2 thùng móp thuộc `PL03` có bảo lưu | Toàn bộ `PL03` hỏng hoặc mất cả 40 thùng |
| Ngoại lệ | Hai thùng ở khu cách ly của B; có người chịu trách nhiệm theo dõi quyết định | Tự suy đã hoàn trả hoặc tự hủy vì khách không chấp nhận |
| Kết quả `VD-L01` | Đã bàn giao có bảo lưu; hồ sơ xử lý bảo lưu còn mở theo chính sách giả định | Đã hoàn tất không ngoại lệ chỉ vì đủ ba mã pallet |
| Tiền | Không phát sinh COD trong dịch vụ `YC-L01` | Tự tạo khoản phải thu hộ bằng giá trị 120 thùng |

Tổng kiểm tra: **118 thùng được chấp nhận + 2 thùng bảo lưu = 120 thùng đã nhận giữ**. Đây không phải giao thiếu hai thùng. Nếu tình huống khác chỉ nhận giữ 118 thùng và chưa tìm thấy hai thùng thì đó mới là sai lệch số lượng cần truy tìm; cách đặt người xử lý và bằng chứng sẽ khác.

### 7.4. Sản phẩm phân tích: bộ quy tắc và tiêu chí nghiệm thu

| Mã | Quy tắc | Tiêu chí đạt |
|---|---|---|
| `QT-01` | Đợt gửi nhiều kiện không thay thế vận đơn và kết quả từng kiện | `K11` hoàn không làm mất kết quả giao `K01`; tổng vẫn hiện kết quả hỗn hợp |
| `QT-02` | Sự kiện đồng bộ lại không tạo kết quả nghiệp vụ lần hai | Gửi lại sự kiện giao `K04` không tăng số giao, số lần giao hoặc tổng COD |
| `QT-03` | Thứ tự tiếp nhận không được tự ghi đè bằng chứng mạnh hơn | Bản xuất phát đến muộn của `K04` được giữ trong lịch sử, không đổi về đang giao |
| `QT-04` | Kiểm đếm phải ghi đơn vị và mức kiểm tra | Biên bản nhận ba pallet chưa kiểm thùng không hiển thị nghiệm thu đủ 120 thùng |
| `QT-05` | Bảo lưu theo đúng phần hàng và vị trí nhận giữ | Hai thùng của `PL03` được cách ly ở B; 118 thùng còn lại không bị đánh hỏng |
| `QT-06` | Dịch vụ không có COD không sinh nghĩa vụ thu hộ từ giá trị hàng | `VD-L01` có kết quả hàng nhưng không tự tạo khoản COD |
| `QT-07` | Đóng giao nhận và đóng tiền theo các điều kiện độc lập | Hồ sơ chênh lệch 20.000 đồng của `YC-K01` còn mở dù 10 kiện đã giao |

Ba lý do thiết kế quan trọng:

1. **Giữ cấp đối tượng:** tác động của một bản quét hoặc POD chỉ lan đến phần hàng được nó chứng minh. Cách này ngăn một kiện hoặc pallet kéo toàn bộ yêu cầu sang trạng thái sai.
2. **Giữ phạm vi bằng chứng:** nhận nguyên pallet, kiểm số thùng và chấp nhận thương mại là các xác nhận khác nhau; lưu rõ chúng giúp giải thích bảo lưu mà không sửa lịch sử.
3. **Giữ dòng tiền riêng:** COD dự kiến, thực thu, nhận nộp và chuyển chủ hàng không bị gộp. Nhờ đó phân biệt được 400.000 đồng chưa thu của hai kiện hoàn với 20.000 đồng thiếu sau thu.

Nhánh biên: nếu B không đồng ý nhận giữ hai thùng móp và hai thùng vẫn nằm trên xe, đầu ra phải đổi theo sự thật đó: B nhận giữ 118 thùng, bên vận chuyển còn giữ hai thùng và cần quyết định tiếp theo. Không được tái dùng kết quả “120 thùng đã nhận giữ ở B” chỉ vì biểu mẫu đầu vào đều ghi ba pallet.

## 8. Lập yêu cầu dịch vụ và màn hình vận hành đúng mô hình

### 8.1. Tiếp nhận yêu cầu

Đừng chỉ đặt trường lựa chọn “kiện/lô” rồi coi bài toán đã xong. Các trường hoặc quy tắc phải phản ánh điều kiện làm thay đổi thao tác:

- Danh sách đơn vị vật lý, số lượng và đơn vị tính; dữ liệu chi tiết nào bắt buộc tại thời điểm nhận.
- Điều kiện cho gom hoặc chia; cấu trúc quan hệ giữa kiện/thùng và đơn vị chứa.
- Điểm lấy, điểm giao, giờ nhận hoặc lịch hẹn và điều kiện tiếp cận cần thiết.
- Nhu cầu xếp dỡ hoặc phương tiện phù hợp; ai cung cấp dịch vụ đó và kiểm tra khi nào.
- Điều kiện kiểm đếm, nhận nguyên niêm phong, bảo lưu và từ chối một phần.
- Dịch vụ COD có được bật không; nếu có, căn cứ phân bổ và xác nhận thu.

Các trường này có thể có giá trị mặc định theo hợp đồng, nhưng người phân tích cần chỉ rõ nguồn mặc định và điều kiện được sửa. Không tự lấy cấu hình của một khách hàng áp cho mọi đơn vị gửi.

### 8.2. Điều hành trong mạng

Màn hình chuyến nên phân biệt **dự kiến xếp**, **thực xếp**, **đã bàn giao** và **thực nhận**. Màn hình điểm xử lý nên cho thấy phần hàng chờ, thiếu căn cứ hoặc có ngoại lệ thay vì chỉ hiển thị một tổng “đã xử lý”.

Với mạng kiện, người vận hành thường cần tra một mã để thấy hướng đi, lần bàn giao, lần giao và POD. Với lô, cần nhìn được phạm vi lô, thành phần đang cùng chuyến, phần đi tách, số lượng tiếp nhận và bảo lưu. Hai nhu cầu có thể dùng chung nền dữ liệu nhưng không nên dùng cùng một màn hình chỉ có một dòng và một trạng thái.

Nếu có báo cáo hiệu suất, phải định nghĩa mẫu số theo đúng cấp: tỷ lệ kiện giao thành công không thể lấy số pallet nhận đủ chia cho số đơn bán hàng. Hàng lô giao một phần cũng cần công bố đang đo lô hoàn tất, pallet nhận hay số thùng chấp nhận. Nếu không, một thay đổi cách đóng gói có thể làm chỉ số trông tốt hơn dù kết quả phục vụ không đổi.

## Lỗi thường gặp và cách sửa

| Cách làm sai | Hệ quả vận hành | Cách sửa cụ thể |
|---|---|---|
| Hàng có pallet luôn được gán vào dịch vụ hàng lô | Kiện gom trên pallet bị mất luồng chia chọn và giao riêng | Phân loại theo hợp đồng, đơn vị xử lý và điểm kết thúc; giữ quan hệ gom tạm thời |
| “Một lô” được lưu thành một đối tượng không có thành phần | Không xác định được pallet/thùng nào thiếu hoặc đã đi trước | Lưu thành phần ở mức dịch vụ cần kiểm soát và hiệu lực khi tách/gom |
| Quét pallet là nghiệm thu đủ chất lượng mọi thùng bên trong | Khiếu nại bị đóng sai vì hệ thống tưởng đã kiểm tra chi tiết | Lưu mức xác nhận, bảo lưu và kết quả kiểm đếm độc lập |
| Mặc định hàng lô phải nguyên xe và đi thẳng | Không mô hình được ghép hàng hoặc trung chuyển hợp lệ | Chốt lựa chọn năng lực và điều kiện dịch vụ riêng, không suy từ chữ “lô” |
| Tự chia COD đều theo số kiện hoặc pallet | Thu sai tiền khi giá trị phần giao khác nhau | Dùng phân bổ được phê duyệt; nếu chưa có thì chờ quyết định, không tự tính |
| Một pallet đến kho nhận làm toàn bộ lô “đã giao” | Che khuất phần hàng chưa đến và nhu cầu xử lý còn mở | Tổng hợp từ từng phần bắt buộc và thể hiện giao một phần/bảo lưu |
| Hai thùng bị bảo lưu được ghi là hai thùng mất | Sai vị trí, sai trách nhiệm và yêu cầu tìm kiếm không cần thiết | Tách số đã nhận giữ khỏi số được chấp nhận; ghi rõ nơi cách ly |
| Gửi lại bản quét hoặc POD tạo thêm lần giao | Số giao, hiệu suất và tiền thu bị tăng giả | Nhận diện cùng sự kiện và giữ nguyên kết quả đã chấp nhận; xử lý xung đột nếu nội dung thay đổi |

## Bài thực hành

### Bài 1: Nhận diện dịch vụ, không nhìn bao bì

Một hãng nhận 48 kiện có 48 địa chỉ giao và vận đơn riêng. Trung tâm đóng 48 kiện vào hai pallet cho chuyến đường dài; điểm đích sẽ tháo pallet để giao từng kiện. Một yêu cầu khác gồm hai pallet hàng cho một kho nhận, có lịch hẹn và biên bản bảo lưu theo số thùng.

Yêu cầu đầu ra: nêu mô hình dịch vụ của từng yêu cầu, đơn vị cần truy vết, ý nghĩa của pallet và điều kiện không được suy từ bản quét pallet. Chỉ rõ vì sao “cả hai đều hai pallet” chưa đủ để dùng cùng quy tắc hoàn tất.

### Bài 2: Phân biệt thiếu hàng với bảo lưu

Vận đơn hàng lô ghi 90 thùng trên ba pallet. Kho nhận xác nhận nhận giữ đủ 90 thùng, chấp nhận 87 thùng và cách ly ba thùng ướt; chưa có quyết định hoàn. Hệ thống hiện ghi “giao thiếu 3 thùng, chờ tài xế mang đến”.

Yêu cầu đầu ra: sửa kết quả theo ba chiều nhận giữ, chấp nhận và ngoại lệ; xác định người đang giữ ba thùng và bước cần chờ. Viết hai tiêu chí nghiệm thu để không tự chuyển ba thùng thành đã hoàn hoặc đã mất.

### Bài 3: Giao tách và đối chiếu tiền

Một đơn có ba kiện A, B, C; COD được duyệt lần lượt 150.000, 250.000 và 600.000 đồng. Dịch vụ cho giao tách. A và B có POD cùng khoản thu tương ứng; C chưa giao. Bản ghi thu của B bị gửi lại nhưng giữ nguyên mã sự kiện. Bộ phận nhận nộp tiền xác nhận đã nhận 390.000 đồng từ nhân viên.

Yêu cầu đầu ra: tính số tiền thực thu phải ghi, khoản nhận nộp, chênh lệch và phần COD chưa thu; nêu trạng thái hàng và tiền riêng. Không coi bản gửi lại là khoản thu mới, không chia đều 1.000.000 đồng cho ba kiện.

### Bài 4: Thiết kế kiểm soát tách pallet và sự kiện đến muộn

Lô `L-40` gồm 40 thùng `T01` đến `T40` trên pallet `P-A`. Chính sách cho tách theo thùng nếu có phê duyệt và bảng kê thành phần. Tại kho trung chuyển, quyết định `QD-17` cho chuyển `T31` đến `T40` sang `P-B` lúc 10:00; sự kiện `EV-TACH-17` lưu đủ mười mã con và chỉ đồng bộ lên máy chủ lúc 10:20. `P-A` được xác nhận giao nhận lúc 10:10 với bảng kê có hiệu lực gồm `T01` đến `T30`. `P-B` vẫn chờ chuyến tại kho trung chuyển. Bản gửi lại của `EV-TACH-17` có cùng mã và nội dung. Dịch vụ không có COD.

Yêu cầu đầu ra: lập bảng hai pallet với thành phần, bên đang giữ và phần chưa giao; viết ba tiêu chí nghiệm thu cho hiệu lực quan hệ, gửi trùng và trạng thái tổng. Nêu dữ kiện cần chờ xác minh nếu sự kiện giao nhận `P-A` chỉ có mã pallet mà không có bảng kê có hiệu lực. Không suy rằng sự kiện nhận sớm hơn trên máy chủ là sự kiện xảy ra trước.

<details>
<summary>Đáp án gợi ý cho 4 bài thực hành</summary>

1. **Nhận diện dịch vụ:** yêu cầu đầu là mạng kiện có gom chặng chung, vẫn cần truy vết 48 kiện và kết quả giao của từng kiện; hai pallet chỉ là đơn vị chứa cho một chặng. Yêu cầu sau quản lý một lô đến một kho và các đơn vị xếp dỡ/thùng theo mức đã chốt. Quét pallet chỉ chứng minh phạm vi quy tắc bàn giao cho phép, không thay cho 48 POD hoặc kiểm chất lượng thùng. Hai yêu cầu có cùng bao bì nhưng khác điều kiện kết thúc nên không thể dùng chung quy tắc tổng hợp.
2. **Nhận có bảo lưu:** đã nhận giữ 90 thùng, chấp nhận 87, ba thùng đang cách ly tại kho nhận. Chưa có căn cứ “mất”, “đã hoàn” hoặc “tài xế đang giữ”. Tiêu chí thứ nhất: khi biên bản nhận đủ 90 ghi bảo lưu ba thùng và có nơi cách ly, kết quả là nhận giữ đủ nhưng chấp nhận có bảo lưu, không mở truy tìm ba thùng thất lạc. Tiêu chí thứ hai: khi mới mở yêu cầu hoàn mà chưa có bàn giao hoàn được xác nhận, ba thùng vẫn ở kho nhận và chưa được ghi đã hoàn. Mỗi tiêu chí giữ đúng vị trí và phạm vi bằng chứng.
3. **Hàng và tiền:** thực thu là 150.000 + 250.000 = **400.000 đồng**; nhận nộp **390.000 đồng**; chênh lệch thiếu sau thu **10.000 đồng**. **600.000 đồng** của C chưa thu, không phải thiếu sau thu. Hàng giao một phần, A và B đã giao, C chưa giao; khoản thu B chỉ tính một lần vì cùng sự kiện được gửi lại. Hồ sơ chênh lệch vẫn mở dù POD A/B hợp lệ; không sửa POD hay chia đều COD để cân sổ.
4. **Tách có hiệu lực:** bảng kết quả phải giữ được phạm vi sau tách:

   | Pallet | Thành phần có hiệu lực từ 10:00 | Bên đang giữ được xác nhận | Kết quả giao |
   |---|---|---|---|
   | `P-A` | `T01`–`T30`, 30 thùng | Bên nhận theo xác nhận 10:10 | Đã giao nhận 30 thùng |
   | `P-B` | `T31`–`T40`, 10 thùng | Kho trung chuyển | Chờ chuyến, chưa giao |

   `L-40` mới hoàn thành phần 30 thùng, còn mười thùng chờ chuyến; không phát sinh COD. Ba tiêu chí: (a) khi xác nhận nhận `P-A` sau mốc tách, chỉ áp kết quả cho thành phần có hiệu lực 30 thùng, không áp danh sách cũ 40 thùng; (b) gửi lại `EV-TACH-17` không tạo thêm pallet, quan hệ thành phần hoặc tăng số thùng; (c) khi `P-B` chưa có nhận giao hợp lệ, tổng lô phải còn phần chưa giao dù `P-A` đã nhận. Nếu bản ghi chỉ có mã `P-A`, cần đối chiếu mốc hiệu lực tách, phiên bản bảng kê và xác nhận phạm vi bên nhận; chờ xác minh phần thiếu căn cứ thay vì tự tuyên bố nhận đủ 40. Thứ tự 10:20 máy chủ nhận không xóa hiệu lực nghiệp vụ từ 10:00 đã được chứng minh.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao một pallet có 40 kiện giao riêng không tự động trở thành một lô vận chuyển chỉ có một kết quả cuối?
2. Một vận đơn hàng lô có bắt buộc đi nguyên xe và không qua trung chuyển không? Cần chốt điều gì trước khi cho tách chuyến?
3. Vì sao “đã nhận giữ 120 thùng” và “đã chấp nhận thương mại 118 thùng” có thể đồng thời đúng?
4. Khi cùng mã sự kiện được gửi lại nhưng số lượng khác, có nên chọn bản nhận sau cùng để cập nhật ngay không?
5. Tại sao hoàn tất bàn giao hàng không tự đóng hồ sơ COD, và dịch vụ không có COD cần xử lý giá trị hóa đơn thế nào?
6. Một báo cáo lấy số pallet được nhận chia cho số đơn bán hàng có thể gây hiểu nhầm gì khi cách đóng gói thay đổi?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. Pallet có thể là đơn vị chứa tạm thời của một chặng; 40 kiện vẫn có định danh, địa chỉ, lần giao và kết quả riêng. Phải dựa vào phạm vi dịch vụ và quan hệ thành phần, không lấy việc gom bao bì làm căn cứ xóa 40 đối tượng giao cuối.
2. Không. Hàng lô có thể ghép hàng, chia tải hoặc qua trung chuyển nếu điều kiện dịch vụ cho phép. Trước khi tách cần chốt quyền phê duyệt, đơn vị nhỏ nhất được tách, quan hệ chứng từ, phân bổ nghĩa vụ và khả năng người nhận tiếp nhận nhiều đợt; nếu không sẽ mất dấu phần còn lại hoặc vi phạm lịch đã cam kết.
3. Nhận giữ ghi sự chuyển giao vật lý, còn chấp nhận thương mại ghi kết quả kiểm tra theo điều kiện. Hai thùng có bảo lưu vẫn có thể đang ở khu cách ly của bên nhận; chúng không tự biến thành hàng mất, hàng trên xe hay hàng đã hoàn.
4. Không. Cùng định danh nhưng khác nội dung là xung đột, không phải bản gửi trùng thuần túy. Cần giữ dấu vết hai bản, xác minh chứng từ/phạm vi và thực hiện điều chỉnh có căn cứ; chọn tùy thứ tự đến có thể tăng sai số lượng hoặc chuyển trách nhiệm sai.
5. Giao hàng, thu tại lần giao, nhận nộp và thanh toán cho chủ hàng là các mốc có bằng chứng khác nhau. POD không chứng minh tiền đã nộp đủ. Với dịch vụ không có COD, giá trị hóa đơn vẫn thuộc phạm vi thương mại liên quan, không tự sinh khoản thu hộ nếu chưa có dịch vụ và điều kiện thu được thống nhất.
6. Hai đại lượng không cùng cấp nên tỷ số không phản ánh trực tiếp mức hoàn tất đơn hay giao hàng. Cùng lượng hàng được đóng nhiều pallet hơn có thể làm chỉ số tăng dù kết quả phục vụ không đổi. Cần định nghĩa mẫu số theo đối tượng và công bố rõ đang đo lô, pallet, kiện hay thùng.

</details>

## Checklist nghiệm thu

Lần theo một kiện hoặc một thùng từ yêu cầu dịch vụ đến kết quả cuối, rồi kiểm chứng:

- [ ] Xác định được quan hệ của phần hàng với đơn, vận đơn, lô và đơn vị chứa tại từng thời điểm liên quan.
- [ ] Phân biệt kế hoạch xếp/bàn giao với xác nhận thực nhận và chỉ rõ bên đang giữ mỗi phần hàng.
- [ ] Có quyền cho tách, đơn vị được tách, bảng kê thành phần và mốc hiệu lực trước khi áp kết quả cho phần đi trước.
- [ ] Chứng từ nhận ghi rõ mức kiểm tra, số lượng, đơn vị tính và bảo lưu; không coi quét pallet là kiểm chất lượng mọi thùng.
- [ ] Gửi lại cùng sự kiện không tăng số lượng, số lần giao hoặc COD; cùng mã khác nội dung đi vào xử lý xung đột.
- [ ] Sự kiện đến muộn được xét theo bằng chứng và hiệu lực, không làm lùi kết quả đã được xác nhận.
- [ ] Hàng nhận giữ nhưng chưa chấp nhận được ghi đúng vị trí, phần bảo lưu và người xử lý; không tự chuyển thành mất hoặc đã hoàn.
- [ ] Nếu có COD, lần theo được phần giao đến khoản thu, bảng kê nhận nộp và chênh lệch; dịch vụ không COD không tự tạo khoản thu hộ.
- [ ] Trạng thái tổng giữ phần chưa giao hoặc còn bảo lưu, không đóng toàn bộ vì một pallet có kết quả.
- [ ] Chỉ số tổng không cộng hoặc chia lẫn đơn, pallet, kiện và thùng khi chưa có quy tắc quy đổi rõ ràng.

Đây là cách rà một quy tắc nghiệp vụ cụ thể, không thay cho kiểm định toàn bộ module hoặc đối chiếu nội dung các bài khác.

## 9. Ghi nhớ

Mạng kiện và vận chuyển hàng theo lô cùng cần nhận diện hàng, tổ chức chặng và chứng minh bàn giao. Khác biệt chính nằm ở **mức quản lý, quy tắc gom/chia, điều kiện năng lực và cách xác nhận kết quả**. Đừng thay định nghĩa nghiệp vụ bằng kích thước bao bì hoặc tên “lô” trên giao diện.

Khi một phần hàng đi khác, được nhận có bảo lưu hoặc phát sinh tiền lệch, mô hình phải giữ được sự thật từng phần. Chỉ sau đó mới tổng hợp lên vận đơn, yêu cầu dịch vụ hay đợt gửi. “Đã nhận pallet”, “đã giao hàng”, “đã chấp nhận thương mại” và “đã đối soát COD” không phải bốn cách nói của cùng một trạng thái.

## Tài liệu tham khảo

- [GS1 System Architecture](https://ref.gs1.org/architecture/system-architecture/): tra cứu sự phân biệt đơn vị logistics vật lý, nhóm phục vụ thương mại và nhóm phục vụ vận chuyển; không đồng nhất mã lô với mã đơn vị chứa.
- [GS1: What is a Logistics unit and how is it identified?](https://support.gs1.org/support/solutions/articles/43000734289-what-is-a-logistics-unit-and-how-is-it-identified-): đối chiếu phạm vi đơn vị logistics và vai trò của định danh SSCC trong nối đối tượng vật lý với thông tin.
- [DHL Việt Nam: Large item shipping](https://www.dhl.com/vn-en/home/dhl-for-your-business/shipping-challenges/heavy-large-or-unusually-shaped-item-shipping.html): tham khảo các yếu tố lựa chọn dịch vụ cho hàng lớn, bất thường và nhu cầu xếp dỡ; không lấy điều kiện của một dịch vụ làm quy tắc chung cho mọi mạng.
