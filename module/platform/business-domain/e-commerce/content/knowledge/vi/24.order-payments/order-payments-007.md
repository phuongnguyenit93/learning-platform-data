# Xử lý đơn có nhiều lần thu và số tiền còn phải trả

> **Trọng tâm bài học:** Xác định số còn phải trả của một đơn có nhiều khoản thu từ nghĩa vụ hiện hành và phân bổ tiền tới từng dòng, thay vì cộng lịch thu hoặc số thông báo thanh toán. **Nguyên tắc cốt lõi:** Ghi nhận mỗi tác động tiền thật đúng một lần, tách khoản đang xử lý khỏi tiền đã trả, và giữ riêng quyền hoàn cùng dư địa từng nguồn để hủy hoặc trả một phần không sinh nợ giả.

## Mục tiêu học tập

Sau bài này, người học có thể:

- Phân biệt phiên bản nghĩa vụ, lịch thu, yêu cầu thu, lần thử, giao dịch thu và phân bổ tới dòng hàng hoặc phí.
- Tính và kiểm chứng T, C, R, N, A, E, U, Q, P tại từng mốc thu, hủy và trả một phần.
- Thiết kế quy tắc dành phần nghĩa vụ cho khoản đang xử lý, ngăn hai yêu cầu đồng thời thu trùng phần nợ cuối.
- Xác định quyền hoàn và chọn nguồn thu còn đủ dư địa sau nhiều lần thu hoặc hoàn, không lấy hoàn tiền làm bằng chứng thay đổi tồn bán.
- Lập đầu ra đối chiếu và tiêu chí nghiệm thu cho thông báo lặp, tiền đến muộn, nghĩa vụ đổi phiên bản và hàng cuối không còn.

## 1. Nhiều lần thu không có nghĩa là cộng mọi con số trên màn hình thanh toán

Một đơn có thể được thu cọc, thu tiếp theo đợt giao, nhận thêm chuyển khoản và được hoàn một phần sau khi trả hàng. Khách cũng có thể bấm trả tiền lần nữa khi một lần thử chưa rõ kết quả, hoặc đối tác gửi nhiều thông báo cho cùng một khoản thu. Câu hỏi “còn phải trả bao nhiêu?” vì vậy phải được trả lời từ **nghĩa vụ hiện hành và các khoản tiền thực sự được áp dụng**, không phải từ số lần khách mở trang trả tiền.

Ví dụ, nghĩa vụ hiện hành của đơn là 900.000 đồng. Có một khoản thu thành công 300.000 đồng và một lệnh thu 400.000 đồng chưa rõ kết quả. Hai thông tin cần hiển thị đồng thời là:

- Còn phải trả theo tiền đã xác nhận: 600.000 đồng.
- Có 400.000 đồng đang được xử lý; không được khởi tạo thêm lệnh 600.000 đồng như thể chưa có lệnh nào.

Nếu 400.000 đồng thành công, còn phải trả giảm xuống 200.000 đồng. Nếu thất bại cuối cùng đã được xác minh, phần đang xử lý được giải phóng và có thể thu tiếp 600.000 đồng theo chính sách. Một thông báo thất bại của lần thử khác không được xóa khoản 300.000 đồng đã thu.

Phạm vi bài này là phân tích nghiệp vụ **một đơn có nhiều khoản thu**, quan hệ với từng dòng hàng, số tiền còn phải trả, tiền thừa và các khoản hoàn. Không thiết kế sổ kế toán đầy đủ hay hướng dẫn tích hợp cổng thanh toán. Mọi số tiền minh họa là đồng Việt Nam, tính theo đồng nguyên; thuế đã nằm trong giá giả định. Không có quy đổi ngoại tệ, tranh chấp thẻ hoặc phí nhà cung cấp bị khấu trừ trong các ca. Nếu dự án có những yếu tố đó, phải mở thêm cấu phần riêng thay vì ép vào một trường “đã thanh toán”.

## 2. Tách nghĩa vụ, lịch thu, lần thử và khoản thu thực tế

### 2.1. Những đối tượng cần được gọi đúng tên

| Đối tượng | Câu hỏi nghiệp vụ nó trả lời | Không được suy ra chỉ từ đối tượng này |
| --- | --- | --- |
| Phiên bản nghĩa vụ của đơn | Khách hiện phải trả cho hàng, phí và điều chỉnh nào? | Tiền đã thu hoặc đã hoàn |
| Lịch hoặc đợt thu | Dự định thu bao nhiêu, vào điều kiện nào? | Một khoản tiền đã tồn tại |
| Yêu cầu thu nghiệp vụ | Đang yêu cầu thu phần nghĩa vụ nào? | Một lần truyền là một yêu cầu mới |
| Lần thử trả tiền | Khách hoặc hệ thống đã thực hiện lần thử nào? | Mỗi lần thử thành công trên giao diện là một khoản thu độc lập |
| Giao dịch thu | Nguồn có thẩm quyền xác nhận khoản tiền nào đã thu? | Đơn đủ hàng hoặc được giao |
| Phân bổ tiền thu | Tiền được áp dụng cho đơn, dòng, phí hoặc kỳ nào? | Đơn còn nợ chỉ bằng tổng thu toàn khách |
| Nghĩa vụ hoàn | Đã xác lập phải trả lại bao nhiêu và vì sao? | Khách đã nhận tiền |
| Giao dịch hoàn | Khoản tiền nào đã thực sự được hoàn theo bằng chứng? | Quyền trả hàng hay nhập bán lại đã hoàn tất |

Đợt thu “khi giao kiện 2” có thể có hai lần thử, chỉ một lần tạo ra giao dịch thu thành công. Ngược lại, hai lần thử có thể thật sự thu hai lần. Trường hợp sau là hai khoản tiền cần xử lý, không được xóa một khoản chỉ vì chúng có cùng số tiền hoặc cùng đơn.

Định danh tối thiểu nên phân biệt: mã đơn, phiên bản nghĩa vụ, mã đợt thu, mã yêu cầu thu nghiệp vụ, mã lần thử, tham chiếu giao dịch nguồn và mã thông báo. Tham chiếu giao dịch cần đặt trong phạm vi nhà cung cấp/tài khoản/phương thức phù hợp; một chuỗi mã trùng ở hai nguồn không mặc nhiên là cùng tiền.

### 2.2. Quyền thu chưa phải tiền đã thu

Với thẻ, một quyền thu có thể cho phép thu nhiều phần. Số được phép thu còn lại và số khách còn nợ là **hai giới hạn khác nhau**. Khách còn nợ 200.000 đồng nhưng quyền thu chỉ còn hiệu lực 150.000 đồng thì không thể mặc nhiên thu 200.000 đồng từ quyền đó. Quyền thu còn 500.000 đồng nhưng khách chỉ còn nợ 200.000 đồng cũng không cho phép thu đủ 500.000 đồng.

Với chuyển khoản, ý định chuyển hoặc ảnh chụp của khách chưa thay thế bằng chứng khoản tiền đã được xác nhận theo quy trình. Với COD, đã giao hàng chưa mặc nhiên đồng nghĩa đã thu hộ; đã thu hộ và đối tác đã chuyển tiền về người bán lại là hai mốc khác nhau. Hợp đồng trạng thái phải nêu nguồn nào có thẩm quyền cho từng mốc.

## 3. Lập sổ nghĩa vụ và sổ tiền, rồi mới tính số còn phải trả

### 3.1. Các đại lượng dùng trong bài

Ký hiệu cho một đơn, một đồng tiền, tại cùng mốc đối chiếu:

| Ký hiệu | Ý nghĩa | Cách dùng |
| --- | --- | --- |
| T | Tổng nghĩa vụ hiện hành đã được chấp nhận | Giá trị hàng và phí sau các điều chỉnh có hiệu lực |
| C | Tổng các giao dịch thu thành công duy nhất | Không cộng lệnh chờ, quyền thu hoặc thông báo lặp |
| R | Tổng giao dịch hoàn thành công duy nhất | Không cộng khoản mới được duyệt hoặc đang chờ |
| N | Tiền thu ròng thực tế, N = C − R | Đối chiếu tiền đã vào trừ tiền đã ra |
| A | Phần tiền ròng đang được áp dụng cho nghĩa vụ hiện hành | Không vượt T trong mô hình của bài |
| E | Tiền ròng chưa áp dụng, gồm tiền thừa đang chờ xử lý | Phải giải thích được nguồn và lý do |
| U | Số còn phải trả đã xác nhận, U = T − A | Không âm; tiền thừa không được trình bày thành nợ âm |
| Q | Nghĩa vụ hoàn đã xác lập nhưng chưa hoàn thành công | Một phần có thể đang được thực hiện |
| P | Khoản thu đang xử lý hoặc chưa rõ kết quả | Kiểm soát khởi tạo tiếp, không tính vào C/A |

Trong phạm vi giả định của bài, không có tiền bị chuyển sang đơn khác hoặc chuyển thành số dư khách:

```text
T >= 0; 0 <= A <= T; E >= 0
N = C - R = A + E
U = T - A
0 <= Q <= E, nếu mọi nghĩa vụ hoàn đã có nguồn tiền thu tương ứng
```

Q không phải một khoản tiền cộng thêm vào E. Nó là phần tiền chưa áp dụng mà người bán đã xác định phải hoàn. Phần còn lại của E, nếu có, phải mang trạng thái như chờ xác minh tiền thừa, chờ xác định đơn hoặc chờ quyết định hợp lệ. Không cho phép một khoản nằm đồng thời ở hai đơn hoặc vừa được áp dụng vừa được dành hoàn.

Đây là mô hình phân tích giao dịch của bài, không tuyên bố thay thế tài khoản kế toán. Nếu hệ thống ghi các điều chỉnh trong sổ khác, phải có phép ánh xạ để vẫn giải thích được U, Q và tiền thực tế.

### 3.2. Vì sao không lấy tổng đơn trừ “đã thu” rồi dừng?

Khi tổng đơn chưa thay đổi, không có tiền thừa và không có khoản hoàn, U có thể tính đơn giản bằng T − C. Nhưng sau khi hủy, trả, thu muộn hoặc hoàn, phép tính đó mất điều kiện áp dụng.

Ví dụ đơn gốc 1.200.000 đồng đã thu đủ. Sau hủy hợp lệ, nghĩa vụ giảm còn 930.000 đồng. Trước khi hoàn 270.000 đồng, A = 930.000, E = Q = 270.000, U = 0. Sau khi hoàn thành công, N = A = 930.000, E = Q = 0, U vẫn bằng 0. **Không phát sinh nợ mới 270.000 đồng chỉ vì số đã hoàn tăng.**

Cũng không được tùy tiện tính `max(0, T - N)` để quyết định tự động thu khi tiền đang bị giữ cho một nghĩa vụ hoàn riêng hoặc chưa xác định được quyền áp dụng. Trước hết phải phân loại và phân bổ khoản tiền. Một số tổng ròng không cho biết người bán đang giữ tiền của dòng nào, nguồn nào hay người trả nào.

### 3.3. Hai cách thể hiện điều chỉnh, chọn một cách nhất quán

Dự án có thể lưu giá trị hiện hành sau hủy/trả thành phiên bản mới, hoặc giữ tổng gốc và sổ điều chỉnh tăng/giảm. Cả hai đều dùng được nếu có quan hệ rõ:

```text
T hiện hành = T gốc + điều chỉnh tăng có hiệu lực - điều chỉnh giảm có hiệu lực
```

Nếu phiên bản v2 đã bao gồm khoản giảm 270.000 đồng thì màn hình không được lấy tổng v2 rồi trừ 270.000 đồng lần nữa. Giữ lịch sử v1 để giải thích xác nhận ban đầu, đồng thời nêu mốc và phiên bản của số nợ hiện tại.

## 4. Thiết kế lịch thu và phân bổ tiền tới phần nghĩa vụ

### 4.1. Điều kiện của một đợt thu

Một đợt thu cần có số tiền dự kiến hoặc cách tính, điều kiện đến hạn, phiên bản nghĩa vụ làm căn cứ, phạm vi dòng/nhóm/phí, nguồn tiền được phép dùng và cách xử lý khi nghĩa vụ thay đổi. Cần phân biệt:

- Đã đến hạn nhưng chưa khởi tạo thu.
- Đã khởi tạo và đang xử lý.
- Thất bại cuối cùng, có thể thử lại theo điều kiện.
- Đã thu một phần hoặc đủ phần được phân bổ.
- Đã hủy đợt do nghĩa vụ giảm hoặc chuyển phương án.

Một lịch thu không tự cấp quyền cho người bán thu thêm. Ví dụ đổi từ giao một kiện sang hai kiện không được tự tăng phí giao hoặc tạo hai lần thu phần phí đã thu. Chính sách thu trước, thu theo giao hoặc trả sau phải được chấp thuận trong quy trình tương ứng.

### 4.2. Một khoản thu có thể trả cho nhiều dòng

Một khoản thu 400.000 đồng có thể được áp dụng 270.000 đồng cho áo và 130.000 đồng cho phí cùng phần hàng khác. Một dòng cũng có thể được thanh toán từ hai khoản thu. Cần bảng quan hệ nhiều–nhiều, không đặt duy nhất một `payment_id` trên đầu đơn rồi coi như đã mô tả đủ.

| Phân bổ | Giao dịch thu | Đích nghĩa vụ | Giá trị |
| --- | --- | --- | --- |
| PA-1 | CAP-A | O-X/L1, phần đơn vị 1 | 270.000 |
| PA-2 | CAP-A | O-X/phí giao | 30.000 |
| PA-3 | CAP-B | O-X/L1, phần đơn vị 2 | 270.000 |

Nếu một khoản thu ban đầu là tiền cọc chung, chưa xác định dòng, phải nêu chính sách áp dụng sau này và ghi sự kiện phân bổ. Không giả vờ đã có phân bổ theo dòng từ trước. Khi cần hoàn, phải truy được nguồn thu, phần quyền được hoàn và khoản đã/đang dùng quyền ấy.

### 4.3. Giá trị dòng là tiền đã chốt, không phải giá hôm nay

Phân bổ giảm giá cấp đơn, giá trị quà/combo và cách xử lý phí phải được chốt trước khi tính thu từng phần. Nếu ba áo thực trả 810.000 đồng thì mỗi áo 270.000 đồng trong ca chia đều; không thu lại 300.000 đồng một áo khi tách đợt. Các tình huống số lẻ cần quy tắc phân bổ phần dư theo đơn vị tiền và tổng kiểm soát, để tổng các phần bằng đúng tổng đã chấp nhận.

Một đợt thu gắn “50% đơn” phải nêu 50% của tổng nào: hàng trước giảm, hàng sau giảm, hay cả phí. Khi đơn thay đổi, tỷ lệ cũ không tự được áp lại để thu bù nếu chưa rõ đó là lịch dự kiến hay một cam kết số tiền cố định.

## 5. Khoản đang xử lý phải chặn thu thừa nhưng không được biến thành tiền đã trả

Giả sử U = 600.000 đồng và lệnh thu 400.000 đồng đang chờ. Nếu hệ thống còn cho khách trả bằng phương thức khác, phải giữ hoặc phân chia phần nghĩa vụ đang được xử lý. Có thể chọn một trong hai chính sách được nêu rõ:

| Chính sách | Thao tác được phép | Hệ quả phải giải thích cho khách |
| --- | --- | --- |
| Khóa toàn bộ phần nợ trong lúc có lần thu chưa rõ | Chỉ kiểm tra hoặc tiếp tục lần hiện tại | Chưa thể mở một lần trả độc lập khác |
| Cho trả phần chưa được lệnh chờ bao phủ | Tối đa 200.000 đồng trong ví dụ | Vẫn còn 400.000 đồng chưa có kết quả |

Nếu được thu phần còn lại, phép kiểm soát phải xét **các phần đang chờ không chồng lấn**, không chỉ đếm số lệnh. Biểu thức `max(0, U − tổng P hợp lệ bao phủ U)` là trần gợi ý trong mô hình không có chồng lấn; không thay thế kiểm tra phiên bản nghĩa vụ, nguồn quyền thu, tiền tệ, sự đồng ý và khả năng xử lý cạnh tranh.

Khi nghĩa vụ giảm trong lúc P đang chờ, phải:

1. Ghi nhận phiên bản nghĩa vụ mới đã có hiệu lực.
2. Xác định lệnh nào có thể dừng hoặc giảm, lệnh nào đã qua điểm không thể thay đổi.
3. Không kết luận thất bại chỉ vì yêu cầu dừng chưa có phản hồi.
4. Chặn lệnh mới có thể làm dùng trùng cùng phần nghĩa vụ.
5. Nếu khoản cũ thực tế đã thu vượt nhu cầu, ghi nhận đủ tiền thật, áp dụng phần hợp lệ và đưa phần thừa vào luồng hoàn.

Giới hạn nguồn quyền thu cũng cần dành phần cho lệnh đang chờ. Hai lệnh cùng đọc “được thu thêm 300.000” không được cùng lấy hết 300.000. Việc giành quyền dùng phần nghĩa vụ và quyền thu phải có một kết quả có thẩm quyền, không dựa vào bộ đếm trên hai trang của khách.

## 6. Quy trình quyết định khi có thêm một kết quả thu

### 6.1. Cửa tiếp nhận bằng chứng

Đối với mỗi kết quả, cần kiểm tra tối thiểu nguồn, phạm vi tài khoản, giao dịch, đơn/lần mua liên quan, loại tác động, số tiền, đồng tiền và mức cuối cùng của trạng thái. Không lấy nội dung ghi chú chuyển khoản hoặc dòng trạng thái từ trình duyệt làm căn cứ duy nhất khi quy trình yêu cầu bằng chứng khác.

Một thông báo cùng giao dịch đã áp dụng chỉ bổ sung bằng chứng hoặc trả lại kết quả nhận trước. Nó không tăng C lần hai. Hai giao dịch thật khác nhau thì phải ghi hai khoản thu, ngay cả khi khoản thứ hai là ngoài dự kiến.

### 6.2. Đối chiếu với nghĩa vụ hiện hành

Luồng dưới đây áp dụng khi nguồn xác nhận khoản thu thành công. Nếu kết quả chưa rõ hoặc đã thất bại cuối cùng, chỉ cập nhật P của đúng yêu cầu theo bằng chứng; không tạo khoản thu C hay phân bổ A từ kết quả đó.

```mermaid
flowchart TD
    A["Nhận kết quả thu thành công có thẩm quyền"] --> B{"Tác động tiền đã ghi nhận?"}
    B -->|"Đã ghi nhận"| C["Bổ sung bằng chứng; không cộng tiền lần hai"]
    B -->|"Chưa ghi nhận"| D["Ghi đủ khoản thu thực tế"]
    D --> E["Kết thúc hoặc cập nhật khoản đang xử lý đúng yêu cầu"]
    E --> F["Đọc nghĩa vụ hiện hành và quyền hàng còn hiệu lực"]
    F --> G["Áp dụng tiền theo dòng hoặc phí được phép"]
    G --> H{"Có phần tiền chưa áp dụng?"}
    H -->|"Có"| I["Phân loại tiền thừa; xác lập nghĩa vụ hoàn nếu đủ căn cứ"]
    H -->|"Không"| J["Tính lại U, P, Q và trạng thái hiển thị"]
    I --> J
    J --> K["Phát hành thay đổi một lần; giữ dấu vết truy ngược"]
    C --> L["Trả kết quả đã có; không phát sinh tác động mới"]
```

Tiền thành công không tự nhận lại đơn đã bị từ chối hoặc tự lấy sản phẩm cuối từ khách khác. Nếu cần phục hồi đơn, đó là quyết định kiểm tra lại nguồn và quyền hiện hành; có thể không còn hàng hoặc ưu đãi ban đầu. Không dùng tiền muộn để viết lại người thắng tranh hàng.

### 6.3. Đổi kết quả phải giữ lịch sử

Nếu nguồn đính chính một giao dịch trước đây ghi nhận sai, cần đối chiếu và ghi điều chỉnh có thẩm quyền. Không xóa khoản cũ khỏi lịch sử hoặc lấy thông báo đến sau cùng ghi đè bất kể loại sự kiện. Bài này không quy định một thứ tự trạng thái chung cho mọi phương thức; người phân tích phải hỏi nguồn nào có thể đính chính và bằng chứng nào làm quyết định có hiệu lực.

## 7. Ví dụ hoàn chỉnh: ba khoản thu, hủy phần chưa giao và trả một phần đã giao

### 7.1. Dữ kiện và chính sách

Đơn O-2407 được chấp nhận theo v1 với các giá trị đã chốt:

| Thành phần | Trước giảm | Giảm đã phân bổ | Thực trả |
| --- | --- | --- | --- |
| L1: 3 áo, 300.000 đồng/áo | 900.000 | 90.000 | 810.000, mỗi áo 270.000 |
| L2: 2 bình, 200.000 đồng/bình | 400.000 | 40.000 | 360.000, mỗi bình 180.000 |
| Phí giao toàn đơn | 30.000 | 0 | 30.000 |
| Tổng | 1.330.000 | 130.000 | 1.200.000 |

Giả định của chính ca này:

- Được phép thu nhiều đợt; khoản thu được áp dụng ở cấp đơn theo các phân bổ giữ lại để truy vết.
- Hai áo và hai bình sẽ giao ở hai kiện; áo còn lại chưa giao có thể hủy. Phí 30.000 đồng tính một lần, không nhân theo kiện.
- Hủy hoặc trả đúng phần được duyệt dùng tiền thực trả đơn vị; không xét lại ưu đãi của phần giữ. Phí không hoàn trong ca.
- Khoản trả một bình chỉ được nhập bán lại sau kiểm tra đạt. Quyết định tiền và bằng chứng kho là hai luồng riêng.
- Các nguồn thu đều được phép hoàn theo quy trình; mỗi lệnh vẫn phải kiểm tra dư địa trên đúng nguồn thu và phân bổ được phép. Đây không phải chính sách mặc định cho mọi nhà cung cấp.

### 7.2. Hai khoản thu đầu và khoản thứ ba đang chờ

| Mốc | Tác động mới duy nhất | C/A/U sau mốc | Khoản đang xử lý |
| --- | --- | --- | --- |
| M0 | Chấp nhận O-2407/v1 | C = A = 0; U = 1.200.000 | Không |
| M1 | CAP-1 thu thành công 360.000 | C = A = 360.000; U = 840.000 | Không |
| M2 | REQ-2 yêu cầu thu 540.000 | C = A = 360.000; U = 840.000 | P2 = 540.000 |
| M3 | CAP-2 thành công 540.000 | C = A = 900.000; U = 300.000 | P2 kết thúc |
| M4 | REQ-3 được gửi, số tiền 300.000 | C = A = 900.000; U = 300.000 | P3 = 300.000 |

Ở M2, không được báo “khách đã trả 900.000”. Chỉ có 360.000 đồng đã xác nhận; 540.000 đồng đang xử lý. Sau M3, nhận lại ba thông báo CAP-2 không làm C tăng thêm 1.620.000 đồng.

Tại M4, REQ-3 đã được khởi tạo hợp lệ theo v1, nhưng kết quả nguồn chưa rõ. Việc khóa phần nghĩa vụ 300.000 đồng ngăn nhân viên mở thêm lệnh 300.000 đồng từ màn hình khác.

### 7.3. Hủy một áo khi kết quả lệnh thu cuối chưa về

Khách yêu cầu hủy áo thứ ba chưa giao. Quyết định hủy CAN-1 có hiệu lực, giải phóng đúng quyền giữ của áo này và làm nghĩa vụ giảm 270.000 đồng:

```text
T(v2) = 1.200.000 - 270.000 = 930.000
C = A = 900.000
U = 930.000 - 900.000 = 30.000
P3 = 300.000, kết quả nguồn chưa rõ
```

Hệ thống yêu cầu dừng phần thu không còn cần thiết, nhưng không nhận được xác nhận cuối cùng. Trong lúc đó, không tạo thêm lệnh 30.000 đồng độc lập chỉ vì U đang là 30.000. Cần tiếp tục đối chiếu REQ-3: nếu nó thất bại cuối cùng thì mới thu 30.000 theo một yêu cầu mới hợp lệ; nếu đã thu thì phân loại tiền thừa.

Bản ghi hủy nêu riêng thay đổi tiền và thay đổi hàng. Chưa thu đủ phí không làm áo đã hủy trở lại phải giao; còn nghĩa vụ hoàn cũng không tự tạo tồn khả dụng nếu hàng đã xuất. Ca này áo chưa xuất nên quyền giữ được nhả theo bằng chứng hủy, không theo kết quả hoàn.

### 7.4. Khoản thứ ba đã thu tại nguồn, thông báo đến sau quyết định hủy

Nguồn xác nhận CAP-3 thực sự thu 300.000 đồng. Đây là sự thật tiền phải ghi nhận, không được sửa thành “chỉ thu 30.000” để làm tổng đẹp.

| Chỉ tiêu sau ghi nhận CAP-3 | Giá trị | Giải thích |
| --- | --- | --- |
| T | 930.000 | Phiên bản v2 đã gồm hủy áo |
| C | 1.200.000 | 360.000 + 540.000 + 300.000 |
| R/N | R = 0; N = 1.200.000 | Chưa có tiền hoàn thành công |
| A | 930.000 | Chỉ áp dụng đủ nghĩa vụ hiện hành |
| E/Q | E = Q = 270.000 | Tiền đã thu vượt nghĩa vụ, xác lập phải hoàn |
| U/P | U = 0; P = 0 | Không thu tiếp, REQ-3 đã có kết quả |

Hoàn RF-1 số tiền 270.000 đồng từ CAP-3. Khi RF-1 đang chờ, R vẫn bằng 0; Q vẫn 270.000, trong đó 270.000 đang được thực hiện. Gửi lại cùng yêu cầu hoặc nhận lại thông báo không tạo một nghĩa vụ hoàn mới.

Khi RF-1 thành công:

```text
C = 1.200.000
R = 270.000
N = A = T(v2) = 930.000
E = Q = U = 0
```

Nguồn báo trừ phí xử lý cho người bán, nếu có trong dự án thật, là cấu phần khác; không tự tăng U của khách bằng phần phí đó.

### 7.5. Giao hai kiện rồi trả một bình

Bốn đơn vị không hủy được giao: 2 áo thực trả 540.000, 2 bình thực trả 360.000, phí 30.000; tổng 930.000 đồng. Không phát sinh thêm nghĩa vụ chỉ vì hai lần giao.

Khách trả một bình thuộc L2; quyết định RET-1 duyệt giảm nghĩa vụ 180.000 đồng. Phiên bản v3 còn:

```text
T(v3) = 930.000 - 180.000 = 750.000
C = 1.200.000; R = 270.000; N = 930.000
A = 750.000; E = Q = 180.000; U = 0
```

Nếu đề xuất RF-2 hoàn 180.000 đồng cũng từ CAP-3 thì tổng RF-1 + RF-2 từ CAP-3 bằng 450.000 đồng sẽ vượt khoản thu 300.000 đồng, nên **không được thực hiện cách chọn nguồn đó**. Phải giữ nguyên quyền hoàn 180.000 đồng nhưng chọn nguồn thu gốc còn đủ dư địa theo phân bổ được phép, chẳng hạn CAP-1 trong chính sách ca. Đây là kiểm tra bắt buộc trước khi chốt lệnh, không phải lỗi chỉ phát hiện sau khi báo khách đã hoàn.

Vì thế bản bàn giao chốt: RF-1 lấy CAP-3 270.000; RF-2 lấy CAP-1 180.000. Sau hai khoản hoàn thành công:

| Nguồn thu | Đã thu | Đã hoàn thành công | Còn giữ |
| --- | --- | --- | --- |
| CAP-1 | 360.000 | 180.000 | 180.000 |
| CAP-2 | 540.000 | 0 | 540.000 |
| CAP-3 | 300.000 | 270.000 | 30.000 |
| Tổng | 1.200.000 | 450.000 | 750.000 |

Khách còn giữ 2 áo và 1 bình: 540.000 + 180.000 = 720.000; cộng phí 30.000 bằng 750.000. U = 0. Bình nhận trả đạt chất lượng mới được nhập bán lại; hoàn thành công trước đó không tự tăng tồn bán.

### 7.6. Hồ sơ bàn giao cuối và bài học thiết kế

Bản kết luận phải nối được bốn phần:

| Phần hồ sơ | Kết quả cần tra được | Lỗi bị chặn |
| --- | --- | --- |
| Nghĩa vụ | v1 1.200.000; CAN-1 −270.000; v2 930.000; RET-1 −180.000; v3 750.000 | Trừ điều chỉnh hai lần hoặc dùng tổng gốc làm nợ hiện tại |
| Thu | CAP-1/2/3 độc lập, tổng 1.200.000 | Đếm thông báo thành tiền hoặc giấu khoản thu muộn |
| Hoàn | RF-1/CAP-3 270.000; RF-2/CAP-1 180.000 | Vượt nguồn thu hoặc dùng một quyền hoàn hai lần |
| Hàng | Hủy 1 áo chưa xuất; giao 4; nhận trả 1 bình; còn giữ 3 | Lấy tiền hoàn làm bằng chứng nhả hoặc nhập tồn |

Bốn lựa chọn quan trọng là giữ phiên bản nghĩa vụ, giữ lệnh thu đang chờ riêng, ghi đủ tiền thật trước khi phân loại phần thừa, và kiểm cả quyền hoàn lẫn dư địa từng nguồn. Nếu chỉ lưu `paid = true`, không thể chứng minh vì sao lần thu cuối 300.000 dẫn đến hoàn 270.000 rồi một khoản hoàn 180.000 từ nguồn khác.

### 7.7. Vì sao chọn bốn quyết định thiết kế này?

| Quyết định chốt cho O-2407 | Lý do và bằng chứng cần giữ | Điều gì sai nếu bỏ qua? |
| --- | --- | --- |
| Giữ v1/v2/v3 và CAN-1/RET-1 thay vì sửa mất tổng cũ | Chứng minh 1.200.000 giảm còn 930.000 rồi 750.000 do đúng áo/bình thực trả; cùng một khoản giảm chỉ phản ánh một lần | Sau RF-2 có thể dùng tổng v1 để đòi khách trả lại 450.000 hoặc trừ giảm hai lần |
| Dành phần nghĩa vụ cho REQ-3 khi chưa rõ, kể cả sau CAN-1 | Yêu cầu dừng chưa chứng minh tiền không được thu; giữ P3 riêng ngăn lệnh mới dùng lại 30.000 còn nợ | Một lệnh 30.000 mới có thể thành công cùng CAP-3, làm thu thừa thêm |
| Ghi đủ CAP-3 = 300.000 trước khi tách E/Q = 270.000 | Sổ tiền khớp nguồn, còn sổ nghĩa vụ chỉ áp dụng 30.000 thiếu sau hủy; từ đó truy được RF-1 | Sửa CAP-3 thành 30.000 sẽ giấu 270.000 tiền thật và mất căn cứ hoàn |
| Kiểm quyền hoàn theo dòng và dư địa từng CAP độc lập | RET-1 cấp quyền 180.000 nhưng CAP-3 chỉ còn 30.000 sau RF-1; chọn CAP-1 theo chính sách ca | Quyền hoàn hợp lệ bị hiểu nhầm thành quyền hoàn từ bất kỳ nguồn nào, vượt CAP gốc |

Nhánh ngoại lệ được chốt rõ tại 7.3–7.5: nếu REQ-3 thất bại cuối cùng sau hủy thì thu mới chỉ 30.000; nếu CAP-3 đã thành công thì không thu tiếp, hoàn 270.000. Ở cả hai nhánh, quyền giữ áo đã hủy không được tái lập chỉ vì tiền đến; việc nhập bán lại bình trả vẫn cần bằng chứng chất lượng riêng.

## 8. Những thay đổi làm sai số nợ nếu chỉ cập nhật đầu đơn

### 8.1. Hủy phần chưa thu khác hủy phần đã thu

Một đơn T = 800.000 đồng, đã áp dụng A = 300.000, U = 500.000. Hủy phần nghĩa vụ 200.000 đồng chưa thu, không có P: T còn 600.000, A vẫn 300.000, U còn 300.000. Không tạo hoàn 200.000 đồng vì chưa có tiền tương ứng đã thu phải trả lại.

Nếu hủy phần đã thu và phân bổ bắt buộc hoàn đúng phần đó, phải xác lập lại A/E/Q theo phạm vi, không tùy ý lấy tiền của phần hủy bù phần còn nợ khi chính sách không cho phép. Do đó một đơn có thể vừa còn phải trả vừa có khoản phải hoàn. Hai nghĩa vụ khác nguồn hoặc khác người trả không được bù trừ ngầm.

### 8.2. Tăng nghĩa vụ sau khi đã thu đủ

Đơn đã trả đủ 500.000 đồng, sau đó khách chấp thuận thêm hàng 120.000 đồng. v2 có T = 620.000, A = 500.000, U = 120.000; cần một yêu cầu thu mới có căn cứ v2. Phản hồi gửi lại của yêu cầu thu v1 không được tự đổi thành 620.000 hoặc thu thêm 120.000.

Nếu thay đổi chưa được chấp thuận, nó là đề nghị/báo giá, chưa làm U tăng. Nhân viên nhập ghi chú “khách lấy thêm” không phải bằng chứng khách đã đồng ý khoản tăng.

### 8.3. Giảm sau khi đã có khoản hoàn đang chờ

Một khoản hoàn chờ không được trừ vào N trước khi thành công. Nó vẫn phải giữ phần quyền hoàn và nguồn thu để lệnh khác không dùng lại. Nếu tiếp tục có hủy/trả, cần tính quyền mới từ phần hàng/giá đã duyệt và loại trừ quyền đã dành; không chỉ lấy toàn bộ chênh T so với tổng thu rồi tạo một lệnh mới.

## 9. Ngoại lệ cần đưa vào quy tắc vận hành

| Tình huống | Kết quả phải giữ | Quyết định tiếp theo |
| --- | --- | --- |
| Hai lần thử đều chưa rõ | Không coi cả hai thất bại; không báo đã thu | Tạm khóa phần chồng lấn và đối chiếu từng lần |
| Hai giao dịch thật đều thành công | Ghi cả hai vào C | Áp dụng một lần cho nghĩa vụ, phân loại và hoàn tiền thừa |
| Cùng giao dịch có nhiều mã thông báo | Chỉ một tác động tiền | Lưu bằng chứng bổ sung, không cộng lại |
| Khoản thu nhầm tiền tệ | Không cộng thẳng vào số VND | Đưa vào ngoại lệ xác minh/hoàn theo quy trình |
| Chuyển khoản chưa xác định đơn | Không giảm U của đơn được đoán từ số tiền | Xác minh liên kết và quyền áp dụng |
| COD giao một phần | Chỉ ghi số thu hộ được nguồn có thẩm quyền xác nhận | Giữ riêng phần chưa thu và khoản đối tác chưa chuyển |
| Quyền thu hết hạn nhưng còn U | U vẫn tồn tại theo nghĩa vụ, không tự được thu từ quyền cũ | Chọn phương án trả mới có sự đồng ý cần thiết |
| Có tiền của người trả khác | Không đổi người nhận hoàn chỉ bằng ghi chú | Áp dụng chính sách nguồn hoàn, kiểm quyền và bằng chứng |
| Hoàn chưa rõ kết quả | Giữ nghĩa vụ và phần nguồn đang được dùng | Đối chiếu trước khi mở lần thử thay thế |
| Đơn dừng vì không giữ được sản phẩm cuối | Không khôi phục quyền hàng từ tiền muộn | Kiểm nguồn mới nếu phục hồi được phép hoặc hoàn theo quyết định |

Phân tích cũng phải chỉ ra người có quyền xử lý chênh lệch, thời hạn vận hành nội bộ và kênh báo cho khách. “Chuyển đối soát” không được là một nhãn không có chủ thể chịu trách nhiệm và không có điều kiện thoát.

## 10. Hợp đồng dữ liệu và cách hiển thị số còn phải trả

### 10.1. Dữ liệu tối thiểu cho một bản đối chiếu

Mẫu dưới đây mô tả bản chiếu sau ca O-2407, không thay cho toàn bộ chứng từ nguồn:

```json
{
  "order_id": "O-2407",
  "currency": "VND",
  "obligation_version": "v3",
  "current_obligation": 750000,
  "successful_captures": 1200000,
  "successful_refunds": 450000,
  "net_received": 750000,
  "applied_amount": 750000,
  "unapplied_amount": 0,
  "outstanding_amount": 0,
  "unresolved_capture_amount": 0,
  "refund_payable": 0,
  "capture_ids": ["CAP-1", "CAP-2", "CAP-3"],
  "refund_ids": ["RF-1", "RF-2"],
  "adjustment_ids": ["CAN-1", "RET-1"]
}
```

Mọi số tổng cần có mốc đối chiếu và trạng thái tính nhất quán. Nếu dữ liệu tiền đang cập nhật còn nghĩa vụ vừa đổi, không được phát hành một số nợ hỗn hợp như thể đã kiểm xong. Có thể hiển thị đang cập nhật cùng số đã xác nhận gần nhất, kèm điều kiện thao tác an toàn.

### 10.2. Màn hình khách khác màn hình đối soát

Trang của khách nên tách:

- Tổng tiền hiện hành và điều chỉnh đã chấp nhận.
- Đã thu xác nhận, khoản đang xử lý, còn phải trả.
- Khoản phải hoàn và trạng thái thực hiện, không nói “đã nhận tiền” chỉ từ phê duyệt.
- Nút trả phần được phép, không mặc định cho trả toàn bộ U khi P đang bao phủ.

Màn hình vận hành bổ sung mã giao dịch, phân bổ, nguồn bằng chứng, chênh lệch, người quyết định và liên kết phiên bản. Chỉ hiển thị thông tin thanh toán cần thiết; không lưu hoặc đưa số thẻ đầy đủ, mã bảo mật hay thông tin đăng nhập vào ghi chú bài toán.

Trạng thái “đã thanh toán” phải có định nghĩa. Trong ca không có nợ nhưng còn phải hoàn, có thể trình bày “không còn phải trả; đang hoàn 180.000 đồng”, không ép thành một nhãn “chưa thanh toán” hoặc “hoàn tất mọi việc”. Cửa xuất kho và cửa kết thúc đơn còn xét quyền hàng, chính sách thu và hậu mãi, không chỉ một nhãn tiền.

## 11. Bộ tiêu chí nghiệm thu có thể kiểm chứng

Các ca kiểm thử cần kiểm số tiền, đối tượng và tác động, không chỉ đọc nhãn cuối:

1. **Cho trước** T = 900.000 và CAP-1 = 300.000 thành công, **khi** đối chiếu, **thì** A = 300.000, U = 600.000 và có thể truy về CAP-1.
2. **Cho trước** cùng CAP-1 được gửi ba lần, **khi** nhận lại, **thì** C vẫn 300.000; chỉ bằng chứng tiếp nhận được bổ sung.
3. **Cho trước** một giao dịch thật thứ hai 300.000, **khi** xác minh thành công, **thì** C tăng đúng một lần; không gộp với CAP-1 vì cùng số tiền.
4. **Cho trước** U = 600.000 và P hợp lệ 400.000, **khi** mở thêm phương thức trả, **thì** không được tạo yêu cầu mới vượt phần chưa được P bảo vệ theo chính sách đã chọn.
5. **Cho trước** hai yêu cầu cùng nhắm 200.000 cuối, **khi** phân xử, **thì** chỉ phần được cấp quyền được khởi tạo; không có hai khoản chờ độc lập cùng dùng hết phần nợ đó.
6. **Cho trước** lệnh thu mất phản hồi, **khi** khách bấm lại, **thì** phục hồi đúng yêu cầu cũ hoặc trả trạng thái chưa rõ; không khởi tạo tiền lần hai.
7. **Cho trước** nghĩa vụ giảm khi lệnh cũ chưa rõ, **khi** tính U, **thì** phiên bản mới được hiển thị cùng P cũ và nút trả được kiểm soát, không coi lệnh cũ thất bại.
8. **Cho trước** CAP-3 trong ca O-2407 thành công sau hủy, **khi** ghi tiền, **thì** C = 1.200.000, A = 930.000, E = Q = 270.000, U = 0.
9. **Cho trước** RF-1 mới đang chờ, **khi** đối chiếu, **thì** R chưa tăng và không được tạo lệnh mới dùng lại 270.000 quyền đang dành.
10. **Cho trước** RF-1 đã hoàn 270.000 từ CAP-3 = 300.000, **khi** đề xuất thêm 180.000 từ CAP-3, **thì** bị chặn vì dư địa nguồn chỉ 30.000 dù quyền hoàn mới có thật.
11. **Cho trước** RF-2 đổi sang nguồn CAP-1 phù hợp chính sách, **khi** hoàn thành công, **thì** tổng R = 450.000, N = T(v3) = A = 750.000, U = 0.
12. **Cho trước** hủy 200.000 phần chưa thu của đơn T = 800.000, A = 300.000, không có P, **khi** điều chỉnh có hiệu lực, **thì** T = 600.000, U = 300.000 và không tạo hoàn giả.
13. **Cho trước** v2 đã bao gồm khoản giảm, **khi** cộng lại các cấu phần, **thì** không trừ chính khoản đó lần hai.
14. **Cho trước** hai người mua món cuối, một người không có quyền hàng nhưng có thu muộn, **khi** đối chiếu tiền, **thì** không lấy quyền của người thắng hoặc tự chấp nhận đơn bị dừng.
15. **Cho trước** hai kiện thuộc một đơn có một phí giao đã chốt, **khi** tạo đợt thu thứ hai, **thì** không nhân phí hoặc tính lại giảm giá theo số kiện.
16. **Cho trước** hàng trả chưa kiểm tra chất lượng nhưng khoản hoàn đã thành công, **khi** tính tồn bán, **thì** không tự tăng khả dụng; các phương trình tiền vẫn đối chiếu độc lập.

## 12. Lỗi thường gặp và cách sửa

| Cách làm sai | Hệ quả nghiệp vụ | Cách sửa |
| --- | --- | --- |
| Cộng lịch thu vào số đã thu | Khách bị báo hết nợ trước khi có tiền | Chỉ C từ giao dịch thành công duy nhất; lịch là kế hoạch |
| Coi quyền thu là tiền đã thu | Giao hàng hoặc báo hoàn tiền khi chỉ có quyền | Phân biệt quyền, lệnh thu, kết quả và điều kiện bàn giao |
| Trừ P vào “đã trả” | Thất bại sau đó làm mất lời giải thích | Hiển thị P riêng và dùng nó kiểm soát thao tác |
| Cho trả U bất kể lệnh chưa rõ | Hai lần thu thật cùng trả một phần nợ | Dành phần nghĩa vụ cho yêu cầu đang xử lý |
| Đếm mỗi thông báo thành giao dịch | C tăng ảo, phát sinh hoàn sai | Dùng danh tính tác động tiền theo nguồn và giao dịch |
| Gộp hai khoản thật vì cùng tiền | Mất dấu tiền thừa của khách | Ghi đủ hai khoản, rồi phân loại áp dụng và hoàn |
| Lấy tổng gốc trừ thu ròng sau hoàn để tính nợ | Sau hoàn hợp lệ khách bị đòi trả lại | Tính theo nghĩa vụ hiện hành và A, giữ R riêng |
| Lấy tổng hiện hành đã giảm rồi trừ giảm lần nữa | T/U thấp hơn nghĩa vụ thực tế | Ghi quan hệ điều chỉnh đã được phản ánh ở phiên bản nào |
| Ép nợ âm thành 0 nhưng giấu phần thừa | Không có ai chịu trách nhiệm hoàn | Tách E, Q, nguồn và lý do, giữ dấu vết đối soát |
| Hoàn theo tổng dư của đơn, không xét nguồn | Lệnh hoàn vượt CAP gốc hoặc sai người trả | Kiểm cả quyền hoàn, phần đã dành và dư địa từng khoản thu |
| Dùng tiền thu muộn để tự nhận lại hàng cuối | Xâm phạm cam kết với khách khác | Giữ quyết định hàng riêng; phục hồi cần nguồn mới hợp lệ |
| Báo đơn kết thúc vì U = 0 | Bỏ sót hoàn chờ, thu thừa hoặc hậu mãi | Tách không còn nợ, không còn khoản chưa rõ và hết mọi nghĩa vụ |

## 13. Bài thực hành

### Bài 1. Hai lần thu và một khoản đang chờ

Đơn A có nghĩa vụ hiện hành 980.000 đồng, không hủy/trả. CAP-A1 thành công 280.000 đồng, CAP-A2 thành công 300.000 đồng. Lệnh A3 đang xử lý 250.000 đồng. Nhận lại hai thông báo của CAP-A2 nhưng không có giao dịch thật mới. Chính sách cho phép thu phần nợ chưa được lệnh chờ bảo vệ.

Yêu cầu: tính C, A, U, P và trần đề nghị thu mới; nêu số nào được hiển thị là đã thu. Nếu A3 thất bại cuối cùng đã xác minh, số nào thay đổi?

<details>
<summary>Tự đối chiếu bài 1</summary>

C = A = 280.000 + 300.000 = 580.000 đồng; U = 980.000 − 580.000 = 400.000 đồng; P = 250.000 đồng. Thông báo lặp không tạo khoản tiền mới. Trần cho một yêu cầu mới là 150.000 đồng nếu các phần không chồng lấn và mọi điều kiện nguồn/quyền vẫn đạt; không phải 400.000 đồng.

Nếu A3 thất bại cuối cùng, C/A/U không đổi vì chưa từng tính A3 vào tiền thành công. P giảm về 0; phần có thể thu mới tăng tối đa tới 400.000 đồng. Đây là thay đổi quyền khởi tạo tiếp, không phải “khách được hoàn lại 250.000”.

</details>

### Bài 2. Giảm nghĩa vụ trong khi lần thu cuối chưa rõ

Đơn B v1 có T = 820.000 đồng, A = C = 600.000 đồng; không có hoàn. REQ-B2 đang xử lý 220.000 đồng. Sau đó hủy hợp lệ một phần chưa giao trị giá thực trả 170.000 đồng; chính sách ca giữ nguyên các phần đã chốt khác. Yêu cầu dừng B2 chưa có kết quả cuối. Sau đó nguồn xác nhận B2 đã thực sự thu 220.000 đồng.

Yêu cầu: tính U ngay sau hủy; có được mở ngay lệnh thu U bằng phương thức khác không? Tính A/E/Q/U khi B2 thành công; số tiền phải hoàn và thu ròng cuối khi hoàn đủ là bao nhiêu?

<details>
<summary>Tự đối chiếu bài 2</summary>

v2 có T = 820.000 − 170.000 = 650.000 đồng. Ngay sau hủy, A = 600.000, U = 50.000, P = 220.000. Không mở ngay lệnh 50.000 đồng khi B2 chưa rõ và đang bao phủ phần ấy; phải đối chiếu hoặc nhận kết quả dừng cuối cùng trước.

B2 thành công làm C = 820.000, R = 0, N = 820.000. Áp dụng A = 650.000, E = Q = 170.000, U = 0, P = 0. Hoàn 170.000 từ nguồn đủ dư địa, kết quả cuối R = 170.000, N = A = T = 650.000, E = Q = U = 0. Không sửa số tiền B2 xuống 50.000; phải giữ 220.000 tiền thật cùng bằng chứng hoàn.

</details>

### Bài 3. Có quyền hoàn nhưng nguồn được chọn không đủ

Đơn C đã thu CAP-C1 = 240.000 đồng và CAP-C2 = 560.000 đồng. Hai khoản đều thành công và được áp dụng đủ T ban đầu 800.000 đồng. RF-C1 đã hoàn thành công 200.000 từ CAP-C1 vì một điều chỉnh hợp lệ; T hiện hành còn 600.000, không còn nợ. Một lần trả hàng mới được duyệt giảm tiếp 150.000 đồng; mọi phần giá/phí khác không đổi. Không có khoản hoàn chờ trước lần mới. Chính sách cho phép phân bổ lần hoàn mới về các nguồn gốc còn đủ dư địa theo bằng chứng được duyệt.

Yêu cầu: tính T/N/A/E/Q/U trước khi thực hiện hoàn mới; lệnh hoàn 150.000 từ CAP-C1 có hợp lệ không? Đưa ra một phương án nguồn hợp lệ và đối chiếu cuối.

<details>
<summary>Tự đối chiếu bài 3</summary>

Sau lần trả mới, T = 450.000 đồng. C = 800.000, R = 200.000, N = 600.000; A giảm về 450.000, E = Q = 150.000, U = 0. Khoản giảm nghĩa vụ không xóa tiền đang giữ.

CAP-C1 chỉ còn 240.000 − 200.000 = 40.000 đồng có thể hoàn nếu không có khoản đang dành khác. Hoàn cả 150.000 từ C1 không hợp lệ. Có thể chọn CAP-C2 cho toàn bộ 150.000 nếu phân bổ và chính sách cho phép; hoặc chia 40.000 từ C1 và 110.000 từ C2 với các bản ghi riêng. Tổng quyền hoàn vẫn chỉ 150.000.

Sau khi hoàn thành công đủ, R = 350.000, N = A = T = 450.000, E = Q = U = 0. Nếu một phần hoàn còn chờ thì chỉ phần thành công tăng R, còn phần chưa xong vẫn ở Q và giữ dư địa nguồn của nó.

</details>

### Bài 4. Bàn giao một đơn nhiều khoản thu có hậu mãi

Đơn D chấp nhận 2 áo giá 250.000 đồng/áo, 1 bình 180.000 đồng và phí 20.000 đồng. Giảm cấp đơn 68.000 đồng phân bổ 50.000 cho hai áo, 18.000 cho bình. Chính sách ca giữ ưu đãi phần còn lại, không hoàn phí và chỉ một lần giữ hàng cho cùng lần mua. CAP-D1 thu 200.000 đồng, CAP-D2 thu 432.000 đồng. Hai lần giao hoàn tất. Khách trả một áo và được duyệt hoàn theo thực trả; tiền hoàn chưa được khởi tạo. CAP-D2 được nguồn gửi lại cùng tham chiếu ba lần. Một nhân viên đề xuất tính nợ bằng tổng gốc trừ thu ròng sau hoàn rồi yêu cầu khách trả tiếp.

Yêu cầu: tính nghĩa vụ gốc, tiền hoàn, nghĩa vụ hiện hành và U trước/sau hoàn; chọn một nguồn hoàn có đủ dư địa; lập bốn tiêu chí Given–When–Then cho chống thu lặp, hoàn, số nợ và tồn hàng trả. Không suy tồn bán từ trạng thái hoàn.

<details>
<summary>Tự đối chiếu bài 4</summary>

Hàng trước giảm 680.000, sau giảm 612.000, cộng phí 20.000 thành T(v1) = 632.000 đồng. Hai áo thực trả 450.000, mỗi áo 225.000; bình 162.000. C = 200.000 + 432.000 = 632.000, không cộng lại ba thông báo CAP-D2.

Trả một áo làm T(v2) = 407.000. Trước hoàn: N = 632.000, A = 407.000, E = Q = 225.000, U = 0. Có thể hoàn 225.000 từ CAP-D2 nếu nguồn và phân bổ được phép, vì 432.000 chưa hoàn còn đủ. Sau thành công: R = 225.000, N = A = T(v2) = 407.000, E = Q = U = 0. Khách giữ một áo 225.000 và bình 162.000, cộng phí 20.000 bằng 407.000.

Bốn tiêu chí mẫu:

1. **Cho trước** CAP-D2 đã ghi nhận 432.000 đồng, **khi** nhận lại cùng giao dịch ba lần, **thì** tổng thu vẫn 632.000, không tăng số đơn, giữ hàng hay lượt mã.
2. **Cho trước** quyền hoàn 225.000 đã được dành cho RF-D1, **khi** gửi lại trong lúc chưa rõ kết quả, **thì** không tạo thêm một quyền hoặc lệnh hoàn độc lập; chỉ thành công mới tăng R.
3. **Cho trước** v2 đã gồm giảm 225.000, **khi** RF-D1 thành công, **thì** U vẫn bằng 0; không dùng tổng gốc 632.000 trừ thu ròng 407.000 để đòi lại 225.000.
4. **Cho trước** áo trả chưa kiểm tra chất lượng, **khi** RF-D1 thành công, **thì** tồn khả dụng chưa tự tăng; chỉ chứng từ chất lượng/nhập lại hợp lệ mới tạo nguồn bán tương ứng.

Đề xuất của nhân viên sai vì trộn tổng gốc với thu ròng sau điều chỉnh. Sửa bằng cách đối chiếu T(v2), A, E, Q và từng nguồn; không sửa lịch sử CAP-D2 hoặc xóa điều chỉnh trả hàng.

</details>

## 14. Câu hỏi tự kiểm tra

1. Vì sao lịch thu đúng hạn hoặc quyền thu còn hiệu lực chưa đủ để tăng C và giảm U?
2. Khi nào hai thông báo cùng số tiền chỉ là một tác động, và khi nào phải ghi nhận hai khoản thu thật?
3. Vì sao U = 0 vẫn chưa chứng minh đơn đã hoàn tất mọi nghĩa vụ với khách?
4. Sau một khoản hoàn thành công đúng quyền, điều kiện nào giúp U không tăng trở lại?
5. Một đơn có thể vừa còn phải trả vừa có khoản phải hoàn không? Vì sao không tự bù trừ?
6. Khi tiền đến muộn cho đơn không giữ được sản phẩm cuối, có được dùng kết quả thu để lấy lại hàng từ khách khác không?

<details>
<summary>Đáp án gợi ý câu hỏi tự kiểm tra 1–6</summary>

1. Lịch là kế hoạch, còn quyền thu chỉ là giới hạn cho phép thực hiện; chưa chứng minh có tiền thành công. Chỉ giao dịch được nguồn có thẩm quyền xác nhận mới vào C, rồi phần được áp dụng hợp lệ mới vào A để giảm U.
2. Phải đối chiếu danh tính giao dịch và loại tác động trong phạm vi nguồn/tài khoản, không dùng số tiền để định danh. Cùng một giao dịch gửi lại không tăng C; hai giao dịch thật khác nhau đều tăng C đúng một lần, dù một khoản là thu thừa cần hoàn.
3. U chỉ mô tả nghĩa vụ chưa được tiền áp dụng bao phủ. Đơn có thể còn Q, E chưa xử lý, P chưa rõ hoặc công việc giao/nhận trả; phải kiểm riêng từng cửa kết thúc, không dùng một nhãn tiền thay mọi trạng thái.
4. Phải dùng T hiện hành đã phản ánh đúng quyết định giảm và A hợp lệ, không ghép T gốc với N sau hoàn. Khi phần thừa được hoàn, R tăng và E/Q giảm tương ứng; tiền đang áp dụng cho nghĩa vụ giữ lại không bị giảm lần nữa chỉ vì hoàn phần đã loại.
5. Có, nếu tiền của phần hủy phải hoàn về đúng nguồn/người trả, trong khi một phần khác vẫn chưa trả. Không bù trừ ngầm vì có thể sai phạm vi áp dụng hoặc quyền của người trả; muốn phân bổ lại cần chính sách và bằng chứng cho phép.
6. Không. Thu thành công là bằng chứng tiền, không cấp lại quyền hàng hay ưu đãi đã mất. Phải giữ khoản thu thật và xử lý hoàn hoặc xét phục hồi bằng nguồn hàng mới theo chính sách, không sửa người thắng tranh hàng.

</details>

## 15. Checklist nghiệm thu

- [ ] Chốt rõ tiền tệ, phiên bản nghĩa vụ và mốc đối chiếu cho mọi số tổng hiển thị.
- [ ] Truy được giá thực trả, giảm giá đã phân bổ và chính sách phí của từng dòng/đơn vị bị hủy hoặc trả.
- [ ] Tách lịch thu, quyền thu, lần thử, giao dịch thành công và khoản đang xử lý trong dữ liệu lẫn màn hình.
- [ ] Nhận lại cùng giao dịch không làm tăng C/R, số đơn, giữ hàng hoặc lượt ưu đãi lần hai.
- [ ] Hai giao dịch thật cùng số tiền vẫn được ghi đủ, phần thừa có lý do và người xử lý.
- [ ] Hai yêu cầu cạnh tranh không cùng sử dụng phần nghĩa vụ cuối hoặc cùng dư địa quyền thu.
- [ ] Nghĩa vụ giảm khi P chưa rõ không tự giải phóng lệnh cũ hoặc mở một lần trả chồng lấn.
- [ ] Đối chiếu được N = C − R = A + E và U = T − A, không dùng nợ âm để che tiền thừa.
- [ ] Mỗi khoản hoàn được kiểm cả quyền theo dòng, nguồn thu gốc và phần nguồn đã/đang dành cho hoàn khác.
- [ ] Khoản hoàn đang chờ chưa tăng R; gửi lại không tạo quyền hoàn hay lệnh độc lập lần hai.
- [ ] Thu muộn không khôi phục quyền sản phẩm cuối; hoàn tiền không tự nhả giữ hoặc tăng tồn bán hàng trả.
- [ ] Tiêu chí nghiệm thu kiểm số tiền và dấu vết chứng từ, bao gồm hủy trước thu đủ, trả một phần, tiền đến muộn và thu/hoàn lặp.

## 16. Bản chốt phân tích trước khi bàn giao

Đối với một yêu cầu “cho đơn trả nhiều lần”, đầu ra cần đủ để đội sản phẩm, vận hành và kiểm thử thống nhất:

- Nghĩa vụ nào đang có hiệu lực, thay đổi theo phiên bản hoặc sổ điều chỉnh ra sao.
- Mỗi đợt được khởi tạo khi nào, bao phủ phần nào và cần sự đồng ý nào.
- Một yêu cầu gửi lại được nhận diện thế nào; hai giao dịch thật được giữ riêng ra sao.
- Tiền đang xử lý dành phần nợ nào và khi nào được giải phóng để thử tiếp.
- Quy tắc áp dụng tiền, tách tiền thừa, xác lập phải hoàn và chọn nguồn hoàn.
- Cách giải thích cùng lúc còn nợ, tiền chờ và tiền phải hoàn mà không bù trừ ngầm.
- Cửa xử lý khi hủy/trả, thay phương thức, tiền đến muộn hoặc hàng cuối không còn.
- Phương trình và chứng từ cho từng dòng, từng nguồn tiền và số tổng hiển thị.

Câu trả lời đúng không chỉ là “đã thu tổng cộng bao nhiêu”. Nó phải chứng minh được **khách còn phải trả cho nghĩa vụ nào, khoản nào đang có kết quả chưa rõ, người bán đang giữ tiền nào không còn được áp dụng và mỗi khoản hoàn lấy từ đâu**. Khi giữ được các ranh giới ấy, thu nhiều lần không làm sinh đơn trùng, giữ hàng trùng hoặc một khoản nợ giả sau hoàn tiền.

## 17. Tài liệu tham khảo

Các nguồn dưới đây là tài liệu chính thức của một nhà cung cấp để đối chiếu khái niệm và giới hạn thực tế, không phải chính sách mặc định cho mọi phương thức. Quy tắc T/A/U, phân bổ theo dòng và quyền hàng trong bài là mô hình nghiệp vụ cần chốt với dự án.

1. [Stripe Docs — Capture a payment multiple times](https://docs.stripe.com/payments/multicapture)
   Tra cứu việc thu nhiều phần trong giới hạn đã được cấp quyền; dùng để phân biệt số còn được phép thu tại nguồn với nghĩa vụ khách còn phải trả.
2. [Stripe Docs — Refund and cancel payments](https://docs.stripe.com/refunds)
   Tra cứu hoàn một phần/nhiều lần, giới hạn tổng hoàn theo khoản thu gốc và trạng thái hoàn; dùng đối chiếu ca chọn nguồn RF-1/RF-2, không nhầm tạo lệnh với đã hoàn xong.
3. [Stripe API Reference — Idempotent requests](https://docs.stripe.com/api/idempotent_requests)
   Tra cứu cách nhận diện yêu cầu gửi lại để tránh thực hiện trùng; dùng phân biệt gửi lại cùng yêu cầu với một yêu cầu thu mới, không coi đây là thay thế cho định danh giao dịch và đối chiếu tiền thật.
