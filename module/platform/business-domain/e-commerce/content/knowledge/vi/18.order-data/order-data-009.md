# Liên kết từng khoản thu và hoàn với dòng hoặc nhóm hàng liên quan

> **Trọng tâm bài học:** Liên kết từng khoản thu và khoản hoàn với đúng dòng hàng, nhóm giao, thành phần tiền và phiên bản nghĩa vụ để giải thích được mọi lần hoàn từng phần. **Nguyên tắc cốt lõi:** Mỗi khoản hoàn phải đồng thời có nguồn thu thành công còn khả dụng và quyền hoàn được duyệt còn hiệu lực; tổng đúng ở đầu đơn không thay thế được bằng chứng ở từng phân bổ.

## Mục tiêu học tập

- Phân biệt nghĩa vụ phải trả, khoản thu, phân bổ thu, quyền hoàn và giao dịch hoàn bằng câu hỏi nghiệp vụ mà mỗi đối tượng giải quyết.
- Thiết kế liên kết nhiều-nhiều giữa nguồn thu và dòng hoặc nhóm, không đếm trùng tiền hàng ở cấp cha và cấp con.
- Tính quyền hoàn từng phần, chia về nguồn gốc và đối chiếu số tiền ròng theo cả nguồn lẫn đích.
- Kiểm chứng quy tắc làm tròn qua nhiều lần trả để bảo toàn tổng theo đơn vị quyền lợi và theo nguồn tiền.
- Đặc tả xử lý gửi lại, kết quả chưa rõ và yêu cầu đồng thời mà không sử dụng hai lần cùng quyền hoàn.
- Xây dựng tiêu chí nghiệm thu và dấu vết đủ để tra ngược từng khoản thu–phân bổ–hoàn.

## 1. Bài toán: biết tiền thuộc về đâu, không chỉ biết đơn đã trả bao nhiêu

Một đơn thương mại điện tử có thể được thu tiền nhiều lần, qua nhiều phương thức, tách giao thành nhiều nhóm và chỉ hoàn một phần. Vì vậy, hai con số `đã thu` và `đã hoàn` ở đầu đơn không đủ để quyết định khách được nhận lại bao nhiêu khi trả một chiếc áo, hủy một nhóm chưa giao hoặc được giảm phí giao hàng.

Câu hỏi nghiệp vụ cần trả lời là: **Khoản tiền nào đã thực sự thu; khoản đó trả cho phần giá trị nào của dòng hoặc nhóm hàng; phần nào đã hoàn, đang chờ hoàn hoặc còn được hoàn?** Mỗi câu trả lời phải lần ngược về bằng chứng và chính sách có hiệu lực lúc quyết định.

Ví dụ, đơn đã thu 1.291.000 đồng nhưng có hai nguồn tiền. Khách trả một sản phẩm trị giá thực trả 243.000 đồng. Nếu hệ thống chỉ lưu số tiền ở đầu đơn, nhân viên có thể hoàn toàn bộ 243.000 đồng về thẻ dù một phần được trả bằng ví. Nếu lại lấy giá niêm yết 300.000 đồng, hệ thống còn hoàn vượt quyền lợi của sản phẩm đó. Cả hai sai lệch đều bị che khuất bởi việc tổng đơn vẫn có vẻ hợp lý.

Bài học thuộc chương **Dữ liệu đơn hàng**, tập trung vào thiết kế quan hệ nghiệp vụ giữa khoản thu, khoản hoàn và đối tượng mà chúng thanh toán. Đây không phải hướng dẫn hạch toán kế toán, chọn cổng thanh toán hay xây toàn bộ quy trình đổi trả. Phân tích thanh toán và giao hàng chỉ xuất hiện ở những điểm làm thay đổi trạng thái tiền, phạm vi hoàn hoặc quyền lợi khách hàng.

## 2. Từ vựng nghiệp vụ và ranh giới cần giữ

### 2.1. Sáu đối tượng không được nhập làm một

| Đối tượng | Ý nghĩa trong đơn hàng | Điều không được suy ra chỉ từ đối tượng này |
|---|---|---|
| Nghĩa vụ phải trả | Số tiền khách phải thanh toán cho hàng hóa, phí giao và các khoản có tên rõ ràng sau ưu đãi | Chưa chứng minh khách đã trả |
| Khoản thu thành công | Một giao dịch đã được nguồn tiền xác nhận thu thành công theo tiêu chuẩn của hệ thống | Chưa biết khoản thu thuộc dòng nào nếu thiếu phân bổ |
| Phân bổ khoản thu | Mối liên kết một phần khoản thu với một phần nghĩa vụ của dòng hoặc nhóm | Không tự tạo thêm tiền và không phải một lần thu khác |
| Quyền được hoàn | Phần giá trị được chính sách và quyết định nghiệp vụ cho phép trả lại | Không có nghĩa giao dịch hoàn đã thành công |
| Lệnh hoàn | Yêu cầu thực hiện hoàn một số tiền từ một hay nhiều khoản thu gốc | Không được tính ngay là tiền khách đã nhận |
| Phân bổ khoản hoàn | Mối liên kết số tiền hoàn với quyền được hoàn, đối tượng được hoàn và khoản thu gốc | Không làm tăng quyền được hoàn hay xóa lịch sử thu |

Một lần thu có thể cấp tiền cho nhiều dòng. Một dòng có thể nhận tiền từ nhiều lần thu. Một lần hoàn có thể giải quyết nhiều dòng được trả cùng lúc. Quan hệ nhiều-nhiều này cần các bản ghi phân bổ, không thể thay bằng một trường `payment_id` duy nhất trên dòng hàng.

### 2.2. Phân biệt các trạng thái tiền gần giống nhau

- **Cho phép thanh toán hoặc giữ hạn mức:** nguồn tiền đã cho phép một mức tiền, nhưng chưa nhất thiết đã thu. Không đưa vào tổng đã thu để tính trần hoàn.
- **Đang xử lý thu:** kết quả chưa rõ. Chưa coi là thất bại để tạo một lần thu mới không kiểm soát, cũng chưa coi là thành công để hoàn từ đó.
- **Thu thành công:** đủ điều kiện vào sổ tiền của đơn theo hợp đồng trạng thái đã xác định. Giao dịch thu tiền khi nhận hàng chỉ được ghi thành công khi có bằng chứng thu phù hợp, không phải ngay lúc chọn phương thức COD.
- **Hủy giữ hạn mức:** giải phóng phần chưa thu. Không phải hoàn tiền đã thu.
- **Hoàn đang xử lý:** đã dành chỗ cho yêu cầu hoàn nhưng chưa được ghi là hoàn thành công.
- **Hoàn thành công:** có bằng chứng kết quả phù hợp; mới được cộng vào số tiền đã hoàn thành công.

Tên trạng thái thực tế có thể khác giữa các nhà cung cấp. Tài liệu yêu cầu phải chỉ rõ trạng thái nào đủ điều kiện cho từng phép cộng. Không dựa vào nhãn mơ hồ như “đã thanh toán” để đồng thời diễn tả giữ hạn mức, thu tiền và đối soát tiền về.

### 2.3. Tiền, ưu đãi và doanh thu là ba góc nhìn khác nhau

Mã giảm giá 139.000 đồng làm giảm nghĩa vụ phải trả; nó không phải khoản khách đã nộp 139.000 đồng để có thể hoàn tiền mặt. Điểm thưởng bị trừ và phiếu quà tặng cũng cần được phân loại theo bản chất của chương trình, không tự động nhập vào cùng nhóm tiền thu.

Trong bài này, ví được dùng trong ví dụ là **số dư tiền thực** có thể dùng thanh toán và được hoàn lại theo chính sách giả định. Nó không phải ví điểm hay mã khuyến mãi. Phí cổng thanh toán, khoản chuyển cho người bán và việc ghi nhận doanh thu nằm ngoài số tiền khách đã trả cho từng dòng, trừ khi có một nghĩa vụ thu khách riêng, được công bố rõ.

`Đã thu − đã hoàn thành công` trong bài là **giá trị tiền ròng gắn với đơn**, không phải lợi nhuận, doanh thu kế toán hay số tiền đã chuyển về tài khoản ngân hàng của người bán.

## 3. Xác định hạt dữ liệu để liên kết

### 3.1. Dòng đơn là danh tính, không phải mã sản phẩm

Một mã sản phẩm có thể xuất hiện hai lần trong cùng đơn do cấu hình, quà kèm, mức giá hoặc quyền ưu đãi khác nhau. Vì vậy, phân bổ phải dùng `order_line_id` ổn định. Mã sản phẩm, tên, màu và kích thước là dữ liệu mô tả để người dùng hiểu, không phải khóa thay thế dòng đơn.

Dòng `L1` gồm hai áo giá thực trả bằng nhau có thể quản lý quyền hoàn theo số lượng. Nếu các đơn vị trong cùng dòng hưởng giá thực trả khác nhau, hệ thống cần tách lớp giá hoặc lưu lịch phân bổ tới từng đơn vị/đợt số lượng. Nếu không làm vậy, câu hỏi “trả một trong ba sản phẩm thì hoàn bao nhiêu?” có thể không có một đáp án duy nhất.

Hạt dữ liệu tối thiểu cần mô tả được:

```text
đơn → dòng đơn → phần giá trị hàng hóa
đơn → nhóm giao → phần phí giao thực trả
khoản thu → phân bổ vào các phần giá trị trên
quyền hoàn → các phần giá trị được phép hoàn
khoản hoàn → phân bổ từ khoản thu gốc về đúng các phần đó
```

### 3.2. Nhóm hàng không mặc nhiên là một nghĩa vụ mới

Nhóm có thể là nhóm giao hàng, nhóm người bán, bộ sản phẩm hoặc nhóm phục vụ phân tích. Chỉ nhóm có ý nghĩa được định nghĩa mới được làm đích phân bổ. Một dòng có thể đồng thời thuộc nhóm người bán và nhóm giao. Nếu tổng hợp cả hai chiều như thể độc lập, cùng một đồng sẽ bị đếm hai lần.

Có hai cách hợp lệ, cần chọn rõ cho từng thành phần:

1. **Ghi trực tiếp ở hạt chi tiết:** tiền hàng gắn với dòng; phí giao gắn với nhóm giao. Nhóm hàng hóa chỉ tổng hợp từ dòng con.
2. **Ghi ở nhóm rồi phân rã:** một khoản tạm gắn vào nhóm, sau đó chia xuống các dòng. Bản nhóm là cấp cha kiểm soát hoặc bản tạm, không được cộng thêm với các bản con vào tổng tiền thực.

Trong ví dụ chính của bài, áp dụng cách thứ nhất. Hàng hóa chỉ ghi ở dòng; phí giao chỉ ghi ở nhóm giao. Hai loại này được phân biệt bằng trường thành phần tiền. Không đồng thời tạo thêm bản tiền hàng cho nhóm G1 rồi cộng với tiền hàng L1 và L3.

### 3.3. Chốt phiên bản nhóm và phiên bản số tiền

Nhóm giao có thể tách hoặc gộp sau khi đặt hàng. Một dòng cũng có thể bị hủy một phần. Bản phân bổ lịch sử phải tham chiếu phiên bản có hiệu lực lúc nó được ghi, thay vì thay đổi theo danh sách thành viên nhóm hiện tại.

Nếu G1 ban đầu gồm L1 và L3, rồi L3 được chuyển sang chuyến khác, khoản phí giao đã thu cho G1 không tự động biến thành phí của chuyến mới. Cần một quyết định điều chỉnh được ghi nhận: giữ nguyên quyền lợi, phân bổ lại phần chưa sử dụng hoặc thay đổi nghĩa vụ theo chính sách. Không sửa ngược bản ghi thu cũ để khiến lịch sử trông như chưa từng tách nhóm.

## 4. Mô hình dữ liệu phục vụ phân tích nghiệp vụ

### 4.1. Những nhóm thông tin cần có

Bảng dưới đây là mô hình khái niệm minh họa. Tên trường có thể đổi khi triển khai, nhưng ý nghĩa và quan hệ phải giữ được.

| Nhóm dữ liệu | Trường quan trọng | Câu hỏi được giải quyết |
|---|---|---|
| Ảnh chụp giá trị phải trả | Đơn, phiên bản giá, dòng/nhóm, loại thành phần, tiền tệ, số lượng, trước giảm, giảm, thực trả | Tại sao khách phải trả số này? |
| Khoản thu | Mã nội bộ, tham chiếu bên ngoài, nguồn tiền, số tiền, tiền tệ, trạng thái, thời điểm có hiệu lực | Tiền nào đã thực sự được thu? |
| Phân bổ thu | Mã phân bổ, khoản thu gốc, đối tượng đích, phiên bản, loại thành phần, số tiền | Đồng tiền này thanh toán phần nào? |
| Quyết định quyền hoàn | Mã yêu cầu, dòng/nhóm, lượng được duyệt, số tiền tối đa, lý do, phiên bản chính sách | Vì sao được trả lại tiền và được bao nhiêu? |
| Lệnh hoàn và lần thực hiện | Mã yêu cầu ổn định, mã lần thực hiện, khoản thu gốc, tham chiếu bên ngoài, trạng thái, số tiền | Đang hoàn lần nào, qua đâu, có bị gửi lại không? |
| Phân bổ hoàn | Khoản hoàn, phân bổ thu gốc, quyền hoàn, đối tượng, loại thành phần, số tiền | Hoàn đang giảm số dư nào? |
| Điều chỉnh và bằng chứng | Bản ghi bị thay thế, lý do, người/quy tắc duyệt, thời điểm, dữ liệu nguồn | Vì sao số dư thay đổi và ai có thể giải thích? |

Phân bổ hoàn nên chỉ đến **bản phân bổ thu gốc**, không chỉ tới khoản thu chung. Như vậy mới chứng minh khoản hoàn của L1 không âm thầm ăn vào phần tiền G2. Mã quyết định quyền hoàn giúp phân biệt “còn tiền để hoàn” với “có lý do và quyền được hoàn”. Cần cả hai.

### 4.2. Phân biệt định danh của yêu cầu và lần thử

Một yêu cầu hoàn 100.000 đồng có thể cần thử lại do mất kết nối. Mã yêu cầu nghiệp vụ giữ nguyên; mã lần thử và mã giao dịch nhà cung cấp có thể khác. Hệ thống phải biết lần nào đã thành công trước khi cho một lần khác thực sự chuyển tiền.

| Khóa | Phạm vi duy nhất điển hình | Tác dụng |
|---|---|---|
| Mã dòng đơn | Trong đơn hoặc toàn hệ thống theo thiết kế | Không nhầm hai dòng có cùng mã sản phẩm |
| Mã khoản thu ngoài | Nhà cung cấp + tài khoản nhận tiền + mã giao dịch | Không ghi nhận lại cùng một lần thu từ thông báo lặp |
| Khóa yêu cầu hoàn | Miền nghiệp vụ + đơn + yêu cầu duyệt hoàn | Nhận biết khách hoặc nhân viên gửi lại cùng yêu cầu |
| Mã lần thực hiện hoàn | Trong yêu cầu hoàn | Theo dõi các lần thử mà không nhân đôi quyền hoàn |
| Mã thông báo ngoài | Nguồn + định danh sự kiện | Loại thông báo trùng; vẫn cần kiểm soát bản chất giao dịch |

Phạm vi khóa phải khớp thực tế tích hợp. Không giả định mã từ hai nhà cung cấp luôn duy nhất toàn cầu. Một thông báo khác mã sự kiện nhưng cùng mã khoản thu cũng không được tạo thành một lần thu mới.

### 4.3. Minh họa quan hệ

```mermaid
flowchart TD
    O[Đơn và ảnh chụp nghĩa vụ] --> L[Dòng hàng và giá trị thực trả]
    O --> G[Nhóm giao và phí thực trả]
    C[Khoản thu thành công] --> A[Phân bổ thu]
    A --> L
    A --> G
    D[Quyết định quyền hoàn] --> L
    D --> G
    R[Yêu cầu và giao dịch hoàn] --> B[Phân bổ hoàn]
    B --> A
    B --> D
    R --> C
```

Sơ đồ cho thấy hai tuyến kiểm chứng: tiền hoàn phải có **nguồn tiền đã thu** và có **quyền hoàn đã được duyệt**. Chỉ có một tuyến là chưa đủ để chuyển tiền.

## 5. Quy tắc phân bổ thu và các số dư kiểm soát

### 5.1. Tách phân bổ nghĩa vụ và phân bổ nguồn thu

Có hai bước khác nhau:

- Chia ưu đãi hoặc phí để biết giá thực trả của mỗi dòng/nhóm.
- Chia các khoản thu đã thành công để biết nguồn tiền nào đã thanh toán cho các giá trị đó.

Bước đầu không chứng minh có tiền; bước sau không được tự đổi giá thực trả. Ví dụ, chia mã giảm giá theo tỷ lệ giá trị hàng không đồng nghĩa bắt buộc chia ví và thẻ theo cùng tỷ lệ. Hệ thống có thể chọn quy tắc nguồn thu khác, miễn được chốt rõ, bảo toàn tổng và không làm mất khả năng hoàn đúng nguồn.

### 5.2. Chọn quy tắc trước khi có hoàn

Quy tắc phân bổ nguồn thu có thể theo tỷ lệ, theo thứ tự thành phần hoặc theo chỉ định hợp lệ khi thanh toán. BA cần làm rõ:

- Phạm vi khoản thu: toàn đơn, nhóm được giao, hay các dòng được khách chọn trả?
- Thứ tự cấp tiền: hàng trước phí, nhóm nào trước, hay chia tỷ lệ cho mọi phần?
- Khi có nhiều nguồn tiền: mỗi nguồn hỗ trợ hoàn như thế nào; có hạn chế đổi nguồn không?
- Một khoản thu về muộn có được phân bổ cho phần đơn đã bị hủy không?
- Số lẻ được xử lý bằng đơn vị tiền nhỏ nhất nào và quy tắc phá hòa nào?
- Bản phân bổ đã chốt có thể thay đổi trong trường hợp nào và ai được duyệt?

Không chờ đến lúc trả hàng mới tự chọn nguồn hoàn có lợi nhất cho thao tác hiện tại. Nếu muốn đổi phương thức nhận hoàn vì nguồn cũ không còn dùng được, cần một ngoại lệ được duyệt, có xác minh và dấu vết riêng. Không sửa bản thu gốc để giả vờ khách đã thanh toán bằng nguồn mới.

### 5.3. Các phương trình cần phân biệt

Các công thức sau áp dụng trong cùng một tiền tệ, không cộng chéo đơn, chỉ tính giao dịch đúng trạng thái đã nêu.

```text
Số tiền khoản thu thành công
  = tổng phân bổ thu đang có hiệu lực + tiền thu chờ xác định đích

Nghĩa vụ hiện hành của một đối tượng
  = phần được các khoản thu thanh toán + phần chưa được thanh toán
    [trong trường hợp không có thu dư hoặc điều chỉnh đặc biệt]

Dư thu ròng của một phân bổ
  = tiền thu được phân bổ − hoàn thành công từ phân bổ đó

Dung lượng nguồn còn có thể dành cho hoàn
  = tiền thu được phân bổ − hoàn thành công − hoàn đang chiếm chỗ

Quyền hoàn còn lại của một quyết định
  = số tiền được duyệt − hoàn thành công − hoàn đang chiếm chỗ
```

Không trừ tiền hoàn khỏi tổng phân bổ thu gốc rồi lại trừ lần nữa ở báo cáo. Phân bổ thu mô tả tiền đã vào; phân bổ hoàn mô tả tiền đi ra. Dư ròng là một số tính từ cả hai.

Tại thời điểm đơn đã thanh toán đủ, không có thu dư và không còn tiền chờ xác định đích, tổng phân bổ thu bằng tổng nghĩa vụ lúc thu. Khi có hoàn hoặc điều chỉnh sau đó, phải đối chiếu với đúng phiên bản nghĩa vụ và các quyết định sau bán, không ép mọi tổng lịch sử luôn bằng nghĩa vụ hiện tại.

### 5.4. Tiền chờ xác định đích là một ngoại lệ nhìn thấy được

Có thể nhận được bằng chứng thu thành công nhưng chưa tìm thấy dòng đơn do sự kiện đến sai thứ tự. Không được làm mất khoản thu hoặc gán tùy tiện vào một dòng còn số dư. Có thể lưu khoản thu ở trạng thái **đã thu, chờ phân bổ**, kèm lý do và hàng đợi xử lý.

Báo cáo phải hiện riêng số tiền này. Không cho phép hoàn theo dòng bằng một bản phân bổ tưởng tượng. Nếu cần trả lại khoản tiền không thể gắn đơn, xử lý như ngoại lệ hoàn khoản thu đã xác minh, với chứng cứ và phê duyệt riêng, không dựng giả một đơn hàng.

## 6. Ví dụ hoàn chỉnh: hai nguồn thu, hai nhóm giao

### 6.1. Giả định của tình huống

Đây là dữ liệu học tập độc lập, đơn vị **đồng Việt Nam**, mọi số tiền là số nguyên. Các mức giá đã bao gồm mọi khoản được tính trong ví dụ; không có một khoản thuế phải cộng thêm. Không suy diễn đây là chính sách thuế hoặc quy định của một sàn cụ thể.

Đơn `DH-2401` có ba dòng. Mã giảm giá cấp đơn bằng 10% tổng tiền hàng sau giảm riêng dòng, chia theo chính cơ sở đó. Phí giao được giữ ở nhóm giao, không chia thêm xuống dòng. G1 gồm L1 và L3; G2 gồm L2. Đây là phiên bản nhóm đã chốt lúc thu.

| Dòng | Hàng và số lượng | Giá niêm yết mỗi đơn vị | Tiền hàng trước giảm | Giảm riêng dòng | Cơ sở chia mã đơn | Mã đơn được chia | Tiền hàng thực trả |
|---|---|---:|---:|---:|---:|---:|---:|
| L1 | Áo xanh cỡ M, 2 chiếc | 300.000 | 600.000 | 60.000 | 540.000 | 54.000 | 486.000 |
| L2 | Giày, 1 đôi | 700.000 | 700.000 | 0 | 700.000 | 70.000 | 630.000 |
| L3 | Tất, 3 đôi | 50.000 | 150.000 | 0 | 150.000 | 15.000 | 135.000 |
| **Tổng** | | | **1.450.000** | **60.000** | **1.390.000** | **139.000** | **1.251.000** |

Mỗi áo thực trả 243.000 đồng; mỗi đôi tất thực trả 45.000 đồng. Trong tình huống này, các đơn vị cùng dòng có quyền tiền hàng bằng nhau. Chính sách giả định giữ nguyên ưu đãi đã phân bổ cho các hàng được giữ lại, không thu hồi mã giảm giá khi khách trả một phần. Nếu doanh nghiệp chọn thu hồi ưu đãi, phải lập nhánh tính khác; không âm thầm đưa quy tắc đó vào ví dụ này.

| Nhóm giao | Thành viên | Phí trước ưu đãi | Giảm phí giao | Phí giao khách thực trả |
|---|---|---:|---:|---:|
| G1 | L1, L3 | 30.000 | 10.000 | 20.000 |
| G2 | L2 | 40.000 | 20.000 | 20.000 |
| **Tổng** | | **70.000** | **30.000** | **40.000** |

```text
Tổng phải trả = 1.251.000 + 40.000 = 1.291.000 đồng
Tổng ưu đãi đã giảm nghĩa vụ = 60.000 + 139.000 + 30.000 = 229.000 đồng
```

229.000 đồng ưu đãi không được cộng vào tiền đã thu. Phần miễn giảm phí giao 30.000 đồng cũng không tạo một quỹ tiền mặt để hoàn thêm cho khách.

### 6.2. Hai khoản thu và các bản phân bổ đã chốt

Ví tiền thực đã thu `C-VI-01` là 300.000 đồng; thẻ đã thu `C-THE-01` là 991.000 đồng. Cả hai thành công, cùng tiền tệ, không có tiền chờ phân bổ. Quy tắc thanh toán của tình huống đã chốt bảng phân bổ dưới đây. Đây là phân bổ **giá trị**, không phải khẳng định ví đã mua riêng chiếc áo thứ nhất hay đôi tất thứ nhất.

| Mã phân bổ | Nguồn thu | Đích | Thành phần | Số tiền |
|---|---|---|---|---:|
| A01 | C-VI-01 | L1 | Tiền hàng | 243.000 |
| A02 | C-VI-01 | L3 | Tiền hàng | 45.000 |
| A03 | C-VI-01 | G1 | Phí giao | 12.000 |
| A04 | C-THE-01 | L1 | Tiền hàng | 243.000 |
| A05 | C-THE-01 | L2 | Tiền hàng | 630.000 |
| A06 | C-THE-01 | L3 | Tiền hàng | 90.000 |
| A07 | C-THE-01 | G1 | Phí giao | 8.000 |
| A08 | C-THE-01 | G2 | Phí giao | 20.000 |

Đối chiếu theo nguồn:

```text
Ví = 243.000 + 45.000 + 12.000 = 300.000
Thẻ = 243.000 + 630.000 + 90.000 + 8.000 + 20.000 = 991.000
Tất cả phân bổ = 300.000 + 991.000 = 1.291.000
```

Đối chiếu theo đích:

```text
L1 = 243.000 + 243.000 = 486.000
L2 = 630.000
L3 = 45.000 + 90.000 = 135.000
G1/phí giao = 12.000 + 8.000 = 20.000
G2/phí giao = 20.000
```

Không tạo thêm một phân bổ tiền hàng `G1 = 621.000` rồi cộng vào tổng. 621.000 đồng là tổng suy ra từ L1 và L3, không phải tiền thu mới.

### 6.3. Khách trả một áo và một đôi tất

Yêu cầu `QH-01` được duyệt trả một chiếc L1 và một đôi L3, hàng đã được chấp nhận trả theo quy trình giả định. Không hoàn phí giao chỉ vì trả một phần, vì phần hàng còn lại của G1 đã được giao. Không có phí trả hàng, không điều chỉnh ưu đãi còn lại và không có yêu cầu hoàn trước đó.

| Đích | Số lượng được trả | Giá thực trả một đơn vị | Quyền hoàn tiền hàng |
|---|---:|---:|---:|
| L1 | 1 | 243.000 | 243.000 |
| L3 | 1 | 45.000 | 45.000 |
| **Tổng** | | | **288.000** |

Chính sách nguồn hoàn giả định là chia theo tỷ trọng nguồn thu đã chốt của chính phần giá trị được hoàn, sau đó hoàn về nguồn gốc. Với các đơn vị bằng giá trong cùng dòng, dùng cùng tỷ trọng cho mỗi đơn vị. Các số ở đây chia hết, chưa phát sinh làm tròn.

| Đích hoàn | Tổng quyền hoàn | Từ ví | Từ thẻ | Kiểm chứng |
|---|---:|---:|---:|---|
| L1/tiền hàng | 243.000 | 121.500 | 121.500 | Mỗi nguồn đã thanh toán một nửa tiền L1 |
| L3/tiền hàng | 45.000 | 15.000 | 30.000 | Ví chiếm 1/3, thẻ chiếm 2/3 tiền L3 |
| **Tổng QH-01** | **288.000** | **136.500** | **151.500** | 136.500 + 151.500 = 288.000 |

Lệnh nghiệp vụ QH-01 cần hai nhánh thực hiện theo nguồn. Phân bổ hoàn lưu đến A01, A04, A02 và A06 tương ứng. Một nhánh thành công không đủ để gắn toàn bộ QH-01 là hoàn tất.

Giả sử thẻ đã hoàn thành công 151.500 đồng, ví vẫn đang xử lý 136.500 đồng:

- Đã hoàn thành công: 151.500 đồng.
- Đang chiếm chỗ để hoàn: 136.500 đồng.
- Tổng quyền đang được QH-01 giải quyết: 288.000 đồng.
- QH-01 có trạng thái hoàn một phần/đang hoàn, không phải hoàn tất và không phải thất bại toàn bộ.
- Một yêu cầu gửi lại không được sử dụng thêm 288.000 đồng hay lấy phần ví đang xử lý để hoàn thêm lần nữa.

Chỉ sau khi cả hai nhánh thành công mới ghi QH-01 đã hoàn đủ 288.000 đồng. Nếu nhánh ví có kết quả không rõ, cần tra soát. Không giải phóng chỗ chỉ vì ứng dụng nội bộ hết thời gian chờ.

### 6.4. Một quyền hoàn phí giao riêng

Sau QH-01 hoàn tất, doanh nghiệp duyệt `QH-02` hoàn 5.000 đồng phí G1 vì một lý do chất lượng giao hàng được chính sách cho phép. Đây là **quyết định bổ sung độc lập**, không phải phần tự động của việc trả áo và tất.

Phí G1 đã được ví cấp 12.000/20.000 = 60% và thẻ cấp 8.000/20.000 = 40%. Vì vậy:

```text
Hoàn từ A03/ví = 5.000 × 60% = 3.000
Hoàn từ A07/thẻ = 5.000 × 40% = 2.000
Tổng QH-02 = 5.000
```

Không hoàn 5.000 đồng từ tiền hàng L1 vì cùng nhóm G1. Loại thành phần phải giữ nguyên: đây là hoàn phí giao, không phải giảm tiếp giá áo. Cũng không dùng 10.000 đồng giảm phí G1 làm cơ sở hoàn; khách chỉ từng trả 20.000 đồng phí cho nhóm này.

### 6.5. Đối chiếu sau khi cả hai quyền đã hoàn thành công

| Đích/thành phần | Đã thu phân bổ | Đã hoàn thành công | Giá trị tiền ròng |
|---|---:|---:|---:|
| L1/tiền hàng | 486.000 | 243.000 | 243.000 |
| L2/tiền hàng | 630.000 | 0 | 630.000 |
| L3/tiền hàng | 135.000 | 45.000 | 90.000 |
| G1/phí giao | 20.000 | 5.000 | 15.000 |
| G2/phí giao | 20.000 | 0 | 20.000 |
| **Tổng** | **1.291.000** | **293.000** | **998.000** |

| Nguồn | Đã thu | Hoàn QH-01 | Hoàn QH-02 | Tổng đã hoàn | Tiền ròng |
|---|---:|---:|---:|---:|---:|
| Ví | 300.000 | 136.500 | 3.000 | 139.500 | 160.500 |
| Thẻ | 991.000 | 151.500 | 2.000 | 153.500 | 837.500 |
| **Tổng** | **1.291.000** | **288.000** | **5.000** | **293.000** | **998.000** |

Kiểm tra chéo: tiền hàng còn lại 243.000 + 630.000 + 90.000 = 963.000 đồng; phí giao còn lại 15.000 + 20.000 = 35.000 đồng; 963.000 + 35.000 = 998.000 đồng. Tổng theo nguồn và tổng theo đích phải khớp, dù hai góc nhìn có cấu trúc khác nhau.

Số lượng còn lại cũng khớp với tiền hàng trong giả định đơn giá bằng nhau: L1 còn một chiếc, L2 còn một đôi, L3 còn hai đôi. Tuy nhiên, tiền ròng phí G1 không thể suy trực tiếp từ số lượng còn lại vì khoản hoàn 5.000 đồng có lý do riêng.

### 6.6. Sản phẩm bàn giao và lý do chọn thiết kế

Bộ hồ sơ hoàn chỉnh của DH-2401 gồm ảnh chụp giá tại mục 6.1, tám phân bổ thu A01–A08 tại mục 6.2, quyết định QH-01 cho hai phần hàng được trả, quyết định QH-02 riêng cho phí giao, các nhánh hoàn về ví/thẻ và hai bảng đối chiếu tại mục 6.5. Một bản ghi hoàn chi tiết phải nối được **mã nhánh thực hiện → QH-01 hoặc QH-02 → phân bổ A tương ứng → khoản thu C gốc**, kèm dòng/nhóm, thành phần, số tiền, tiền tệ, trạng thái và phiên bản liên quan. Hai bảng tổng chỉ là cách xem hồ sơ này, không thay thế các liên kết chi tiết.

| Lựa chọn thiết kế | Vì sao cần lựa chọn này | Bằng chứng đầu ra phải kiểm tra |
|---|---|---|
| Tiền hàng ở dòng, phí ở nhóm giao | Tránh cộng lại tiền hàng G1 đã có trong L1 và L3; giữ được quyền hoàn phí độc lập | Tổng tám phân bổ là 1.291.000 đồng, không có phân bổ tiền hàng G1 cộng thêm |
| Hoàn tham chiếu phân bổ thu, không chỉ mã khoản thu | Cùng một khoản thu cấp tiền cho nhiều đích; mã khoản thu đơn lẻ không chỉ ra dòng nào đang bị giảm số dư | Phần hoàn áo từ ví trỏ A01, không dùng A03 chỉ vì cùng nguồn ví |
| QH-01 và QH-02 là hai quyết định riêng | Trả một phần hàng không tự phát sinh quyền hoàn phí giao theo chính sách giả định | QH-01 chỉ có 288.000 đồng tiền hàng; QH-02 có 5.000 đồng phí G1 và lý do riêng |
| Lưu trạng thái từng nhánh và số đang chiếm chỗ | Một nguồn có thể thành công trước nguồn khác; kết quả chưa rõ vẫn có thể chuyển tiền về sau | Khi thẻ QH-01 đã xong, hồ sơ ghi thành công 151.500 và đang chiếm chỗ 136.500 đồng, chưa đóng toàn yêu cầu |

Nhánh ngoại lệ cần đưa vào bản bàn giao là **ví chưa rõ kết quả sau khi thẻ QH-01 đã thành công**. Không chuyển phần ví sang thẻ và không tạo lại toàn bộ QH-01. Dùng bảng quyết định sau để cả đội vận hành và kiểm thử thực hiện cùng cách:

| Given | When | Then |
|---|---|---|
| Nhánh thẻ QH-01 thành công, nhánh ví đang xử lý | Người dùng gửi lại QH-01 với cùng nội dung | Trả hồ sơ hiện có; tổng đã thành công vẫn 151.500 đồng và chỗ ví vẫn 136.500 đồng |
| QH-01 đã được chốt nội dung | Yêu cầu cùng khóa đổi số tiền hoặc đổi dòng hoàn | Báo xung đột; không thay nội dung cũ và không thay bất kỳ số dư nào |
| Kết quả ví chưa rõ | Thao tác nội bộ hết thời gian chờ | Giữ chỗ và chuyển tra soát; không ghi thất bại dứt điểm chỉ từ việc hết thời gian chờ |
| Có bằng chứng ví hoàn thành công đúng giao dịch | Nhận kết quả lần đầu hoặc nhận lại cùng kết quả | Chuyển đúng 136.500 đồng từ đang chiếm chỗ sang đã hoàn một lần; QH-01 hoàn đủ 288.000 đồng |

## 7. Trả nhiều lần và làm tròn mà không thất thoát một đồng

### 7.1. Không lấy phần trăm mới theo số dư tùy lúc

Nếu một dòng được thanh toán bằng nhiều nguồn, cần chọn một quy tắc ổn định cho những lần trả từng phần. Không để lần đầu chia theo tiền thu ban đầu, lần sau lại tùy ý ưu tiên thẻ và lần cuối lấy số dư còn sót. Cách đó có thể làm khách nhận khác nguồn giữa các lần thao tác giống nhau, khó giải thích hoặc vượt hạn mức hoàn của nguồn.

Có thể lưu phân bổ nguồn theo từng đơn vị hoặc tính quyền hoàn lũy kế theo một quy tắc đã chốt. Trong ví dụ DH-2401, mỗi áo có phần hoàn ví 121.500 và thẻ 121.500; mỗi đôi tất có phần ví 15.000 và thẻ 30.000. Trả hết mọi đơn vị sẽ tiêu hết đúng phân bổ tiền hàng ban đầu của từng nguồn.

### 7.2. Ví dụ làm tròn độc lập

Ví dụ sau độc lập với DH-2401. Dòng X có ba đơn vị giống nhau, tổng thực trả 100.000 đồng. Quy tắc phân bổ tiền hàng chốt lần lượt 33.334, 33.333 và 33.333 đồng cho ba đơn vị quyền lợi có mã U1, U2, U3. Nếu không phân biệt đơn vị vật lý, hệ thống dùng các suất quyền lợi theo thứ tự trả được duyệt; thứ tự này phải cố định và tra được.

Ví đã thanh toán 40.000 đồng; thẻ thanh toán 60.000 đồng. Quy tắc chia nguồn dùng phương pháp phần dư lớn nhất cho từng suất, với tổng chốt phải bảo toàn được nguồn:

| Suất quyền lợi | Tổng tiền hàng | Ví | Thẻ |
|---|---:|---:|---:|
| U1 | 33.334 | 13.334 | 20.000 |
| U2 | 33.333 | 13.333 | 20.000 |
| U3 | 33.333 | 13.333 | 20.000 |
| **Tổng** | **100.000** | **40.000** | **60.000** |

U1 có phần ví chính xác 13.333,6 đồng và phần thẻ 20.000,4 đồng; lấy sàn trước rồi cấp một đồng còn lại cho phần dư lớn hơn của ví. U2 và U3 có phần ví 13.333,2 đồng, phần thẻ 19.999,8 đồng; một đồng còn lại thuộc thẻ. Bảng chốt thỏa cả tổng mỗi suất và tổng mỗi nguồn.

Nếu ba lần hoàn đều lấy 100.000/3 rồi làm tròn thành 33.333, khách thiếu một đồng. Nếu mỗi lần lại làm tròn lên thành 33.334, tổng hoàn vượt hai đồng. Cách an toàn là dùng các suất đã chốt hoặc thuật toán lũy kế có lưu phiên bản, đồng thời kiểm soát tổng theo nguồn. Không mặc định làm tròn từng ô độc lập sẽ bảo toàn mọi tổng trong các tình huống phức tạp hơn.

### 7.3. Quy tắc phần dư lớn nhất khi chia một tổng

Với tổng A cần chia cho các đối tượng có trọng số hợp lệ:

1. Tính phần lý thuyết của mỗi đối tượng bằng cùng một độ chính xác nội bộ.
2. Lấy phần nguyên theo đơn vị tiền nhỏ nhất cho phép.
3. Tính số đơn vị còn dư bằng A trừ tổng phần nguyên.
4. Cấp từng đơn vị còn dư theo phần thập phân giảm dần; nếu bằng nhau, dùng thứ tự khóa ổn định đã công bố.
5. Lưu kết quả được chốt, cơ sở tính và phiên bản quy tắc.

Nếu có hai chiều ràng buộc cùng lúc, chẳng hạn tổng mỗi đơn vị và tổng mỗi nguồn, phải xác minh cả hai sau phân bổ. Không gọi một bảng là hợp lệ chỉ vì tổng cuối cùng toàn đơn đúng.

## 8. Quy trình quyết định và cập nhật dữ liệu

### 8.1. Khi ghi nhận khoản thu

1. Xác định giao dịch bằng định danh nguồn và chứng cứ trạng thái, chống ghi lại giao dịch đã tồn tại.
2. Tìm đúng đơn, tiền tệ và phiên bản nghĩa vụ. Nếu chưa tìm được, đưa vào ngoại lệ chờ xác định đích.
3. Kiểm tra khoản thu có nằm trong phạm vi được chấp nhận không, đặc biệt với đơn đã hủy hoặc đã thu đủ.
4. Lập các phân bổ theo quy tắc đã chốt. Kiểm tra tổng và đối tượng đích.
5. Lưu kết quả như một lần ghi nhận nhất quán: không để đầu đơn báo thu đủ mà các dòng vẫn chưa có phân bổ do ghi dở dang.
6. Phát hành trạng thái dùng cho bước tiếp theo. Quyết định giữ tồn, xuất hàng hoặc cấp quyền nhận hàng không chỉ căn cứ vào việc có một yêu cầu thanh toán.

Nếu khách gửi lại yêu cầu đặt hàng vì chưa nhận phản hồi, hệ thống không được tạo một bộ phân bổ mới cho cùng khoản thu. Khóa đặt hàng và khóa thu tiền là hai lớp khác nhau; cả hai phải dẫn đến cùng thực thể đã có khi đó là yêu cầu lặp hợp lệ.

### 8.2. Khi đề xuất hoàn

1. Xác định dòng, nhóm, thành phần và số lượng cần xử lý; không chỉ nhập một con số ở đầu đơn.
2. Xác định quyền hoàn theo ảnh chụp giá đã chốt và chính sách áp dụng cho lý do trả/hủy/bồi hoàn phí.
3. Tra các khoản thu thành công và phân bổ thu gốc liên quan.
4. Trừ số đã hoàn và số đang chiếm chỗ ở cả nguồn tiền lẫn quyền hoàn.
5. Lập kế hoạch hoàn theo nguồn, kiểm tra tổng, tiền tệ và quy tắc làm tròn.
6. Giữ chỗ nhất quán cho số tiền và số lượng được duyệt trước khi cho phép một yêu cầu khác cùng sử dụng quyền đó.
7. Gửi thực hiện với khóa chống lặp; lưu phản hồi và bằng chứng.
8. Khi nhận kết quả, chuyển đúng nhánh sang thành công, thất bại xác định hoặc chưa rõ; cập nhật trạng thái tổng hợp từ các nhánh.

Đây là yêu cầu nghiệp vụ về tính nhất quán, không bắt buộc một kỹ thuật khóa cơ sở dữ liệu cụ thể. Nhóm phát triển cần chứng minh bằng kiểm thử đồng thời rằng hai yêu cầu không thể cùng tiêu hết một số dư.

### 8.3. Khi sửa lỗi phân bổ

Nếu thu đúng 200.000 đồng nhưng gán nhầm 50.000 đồng từ L1 sang L2, sửa phân bổ không phải thu thêm hay hoàn tiền thật. Cần ghi điều chỉnh có cặp giảm ở đích sai và tăng ở đích đúng, tham chiếu bản gốc, lý do và thẩm quyền. Tổng khoản thu không thay đổi.

Nếu đã có hoàn dựa trên phân bổ sai, không được chỉ chuyển bản phân bổ thu đi rồi bỏ mặc liên kết hoàn bị mất nguồn. Phải xác định tác động, khóa phần liên quan nếu cần, và thực hiện quy trình sửa lỗi được duyệt sao cho chuỗi thu–phân bổ–hoàn vẫn truy được. Giao diện không được cho sửa trực tiếp số tiền lịch sử đã thực hiện như sửa một ô ghi chú.

## 9. Những nhánh ngoại lệ cần đặc tả riêng

Các ca dưới đây độc lập với số liệu DH-2401, trừ khi có nói rõ. Không cộng dồn tiền của chúng vào ví dụ chính.

| Tình huống | Quyết định nghiệp vụ cần có | Bằng chứng dữ liệu cần giữ |
|---|---|---|
| Giữ hạn mức thành công nhưng chưa thu | Hủy phần giữ khi hủy đơn; không tạo hoàn tiền mặt cho phần chưa thu | Mã giữ, phần đã thu nếu có, kết quả giải phóng |
| Thu về sau khi đơn bị hủy vì hết hàng | Không mở lại đơn hoặc hứa giao hàng chỉ vì tiền về; xác định hoàn hay phương án được duyệt | Trạng thái hủy trước đó, khoản thu muộn, quyết định xử lý |
| Hai người mua sản phẩm cuối | Chỉ đơn thắng giữ tồn được tiếp tục theo cam kết; khoản thu của đơn không có quyền nhận hàng phải vào luồng xử lý ngoại lệ | Mã giữ tồn, kết quả tranh chấp, khoản thu của đúng đơn |
| Thông báo thu hoặc hoàn đến hai lần | Ghi nhận kết quả một lần và trả lại kết quả đã có cho yêu cầu lặp | Định danh giao dịch, khóa lặp, lịch sử nhận thông báo |
| Hai nhân viên cùng duyệt hoàn một dòng | Chỉ tổng quyền hợp lệ được giữ chỗ; yêu cầu còn lại bị từ chối hoặc giảm phạm vi rõ ràng | Quyền còn lại trước/sau, số lượng giữ chỗ, kết quả xung đột |
| Một nguồn hoàn thành công, nguồn kia chưa rõ | Giữ trạng thái tổng hợp một phần; không hoàn lại nhánh đã thành công | Trạng thái từng nhánh, số chiếm chỗ, lần tra soát |
| Phí giao một nhóm được hoàn nhưng hàng được giữ | Hoàn đúng thành phần phí của nhóm, không làm dòng hàng thành đã trả | Quyết định quyền phí, phân bổ phí gốc, lý do |
| Hủy toàn bộ nhóm chưa giao | Tách quyền tiền hàng và quyền phí giao theo chính sách; không tự coi cả hai luôn bằng nhau | Thành viên nhóm tại thời điểm hủy, từng quyền được duyệt |
| Thu dư do có hai giao dịch thật khác nhau | Ghi nhận đủ hai giao dịch, cô lập thu dư và xử lý hoàn; không xóa bớt một giao dịch để tổng trông đúng | Cả hai mã thu, nguyên nhân thu dư, quyết định trả lại |
| Đơn đa tiền tệ hoặc hoàn khác tiền tệ | Không dùng công thức một tiền tệ của bài như thể không có tỷ giá; xác định số gốc, số quy đổi và chính sách chênh lệch | Tiền tệ, tỷ giá/nguồn quy đổi, phí và quyết định liên quan |
| Nguồn cũ không nhận hoàn | Không âm thầm chuyển sang tài khoản khác; đi qua luồng ngoại lệ được duyệt | Kết quả nguồn cũ, xác minh người nhận, phê duyệt đổi nguồn |
| Có tranh chấp hoặc khoản tiền bị thu hồi ngoài luồng hoàn | Không giả ghi thành hoàn thông thường rồi cho hoàn thêm; khóa/điều chỉnh dung lượng tiền theo trạng thái được xác minh | Mã vụ việc, nguồn tiền, tác động số dư, quyết định xử lý |

Một đơn thua tranh chấp tồn có thể cần hoàn tiền nhưng **không có nghĩa được tiếp tục phân bổ sang dòng của đơn thắng**. Hai đơn có cùng sản phẩm vẫn là hai tập quyền và tiền độc lập.

Phân bổ tiền cũng không tự động giải phóng tồn kho. Trả hàng được nhận, hàng đủ điều kiện nhập lại kho và tiền đã hoàn là các sự kiện khác nhau. Chỉ liên kết chúng bằng tham chiếu và quy tắc đúng, không đổi trạng thái kho chỉ vì thấy một giao dịch hoàn thành công.

## 10. Giao diện và báo cáo cần giải thích được cho vận hành

### 10.1. Màn hình xử lý theo dòng/nhóm

Khi nhân viên mở một dòng, nên nhìn được trong cùng ngữ cảnh:

- Số lượng đặt, hủy, đã được chấp nhận trả và đang chiếm chỗ cho yêu cầu trả; không nhập nhằng với số lượng đã giao.
- Giá niêm yết, ưu đãi đã phân bổ, tiền hàng thực trả và phiên bản giá dùng để xét hoàn.
- Từng nguồn thu đã thành công, số tiền phân bổ vào dòng và tham chiếu xác minh.
- Tiền đã hoàn thành công, đang xử lý, thất bại xác định và phần quyền chưa dùng.
- Phí thuộc nhóm giao nào, có được hoàn trong yêu cầu này không và vì sao.
- Tổng đề xuất, nguồn sẽ nhận hoàn, trạng thái từng nhánh và điều kiện khiến hệ thống chặn thao tác.

Không dùng một nhãn “còn lại” cho cả tiền còn trong nguồn, quyền hoàn còn lại và số khách còn nợ. Ba số đó trả lời ba câu hỏi khác nhau.

### 10.2. Báo cáo đối chiếu ba chiều

| Chiều xem | Cần tổng hợp | Dấu hiệu lỗi điển hình |
|---|---|---|
| Theo giao dịch nguồn | Thu thành công, đã phân bổ, chưa phân bổ, hoàn thành công, hoàn chiếm chỗ | Phân bổ lớn hơn thu; hoàn cộng chiếm chỗ lớn hơn nguồn khả dụng |
| Theo dòng/nhóm và thành phần | Nghĩa vụ, nguồn đã trả, quyền hoàn, đã hoàn, chiếm chỗ, tiền ròng | Hoàn phí bị ghi thành tiền hàng; dòng không có thu vẫn có hoàn thường |
| Theo yêu cầu nghiệp vụ | Số được duyệt, các nhánh thực hiện, tổng thành công, phần còn chờ, lỗi | Đầu yêu cầu báo xong khi một nhánh còn chờ; cùng quyền bị dùng ở hai yêu cầu |

Các báo cáo cần cùng mốc cắt dữ liệu và cùng định nghĩa trạng thái. Báo cáo tiền thu theo thời điểm hiệu lực của nguồn và báo cáo nhân viên theo thời điểm tiếp nhận có thể lệch tạm thời dù không sai; phải hiển thị rõ cơ sở thời gian thay vì sửa số để buộc khớp.

### 10.3. Giới hạn hiển thị dữ liệu nguồn tiền

Nhân viên cần biết nguồn nào đã thu và được hoàn, không cần thấy toàn bộ số thẻ hoặc thông tin xác thực. Dùng định danh nguồn nội bộ, tên phương thức và phần nhận diện đã che theo quyền. Nhật ký vẫn cần đủ mã tham chiếu để đội có thẩm quyền tra soát. Không đưa dữ liệu nhạy cảm vào ghi chú tự do chỉ để tiện tìm kiếm.

## 11. Tiêu chí nghiệm thu minh họa

Các tiêu chí dưới đây dùng giả định của DH-2401 khi có nhắc mã đơn. Mỗi tiêu chí còn lại nêu điều kiện độc lập, không mặc nhiên cộng vào số tiền của đơn đó.

### Nhóm A — Đúng đích và bảo toàn số tiền

1. **Phân bổ đủ theo nguồn:** Với C-VI-01 thành công 300.000 đồng, khi chốt A01–A03 thì tổng bằng 300.000 đồng và không còn tiền chờ phân bổ của nguồn này.
2. **Không tạo tiền từ nhóm:** Khi xem tổng tiền G1, tiền hàng 621.000 đồng được suy ra từ L1 và L3; hệ thống không cộng lại 621.000 đồng như một khoản thu độc lập.
3. **Đúng loại thành phần:** Khi hoàn 5.000 đồng phí G1 theo QH-02, tiền hàng L1, L3 và số lượng trả không thay đổi; chỉ số phí giao đã hoàn tăng.
4. **Đúng đối tượng tồn tại:** Nếu đích phân bổ là một dòng thuộc đơn khác, hệ thống từ chối chốt và không thay đổi bất kỳ số dư nào của hai đơn.
5. **Đúng tiền tệ:** Nếu khoản thu và nghĩa vụ khác tiền tệ mà chưa có quy tắc quy đổi hợp lệ, hệ thống không cộng trực tiếp hai số để đánh dấu thanh toán đủ.
6. **Không vượt khoản thu:** Với một khoản thu 100.000 đồng, đề nghị tổng phân bổ 100.001 đồng bị từ chối toàn bộ; không để một số dòng đã nhận phân bổ còn dòng khác báo lỗi.

### Nhóm B — Trả một phần và đúng nguồn hoàn

7. **Giá thực trả:** Khi duyệt trả một áo L1 trong DH-2401, không có ngoại lệ khác, quyền hoàn tiền hàng là 243.000 đồng, không phải 300.000 hay 270.000 đồng.
8. **Tách nguồn theo dòng:** Với QH-01, kế hoạch hoàn tạo tổng ví 136.500 và thẻ 151.500 đồng, từng phần tham chiếu đúng phân bổ thu gốc.
9. **Không tự hoàn phí:** Với QH-01 chỉ có quyền tiền hàng, không tự thêm 20.000 đồng phí G1 vào lệnh hoàn.
10. **Không hoàn ưu đãi thành tiền:** Khi tính quyền hoàn L3, hệ thống không cộng 15.000 đồng mã giảm đã phân bổ cho cả dòng vào 45.000 đồng của một đôi tất được trả.
11. **Bảo toàn nhiều lần trả:** Với dòng X ở ví dụ làm tròn, ba lần trả đủ ba suất tạo tổng hoàn 100.000 đồng, gồm ví 40.000 và thẻ 60.000 đồng.
12. **Bảo toàn lịch sử:** Khi giá danh mục thay đổi sau mua, tiền hoàn của một áo L1 vẫn dựa trên ảnh chụp thực trả 243.000 đồng theo giả định giữ ưu đãi của đơn.

### Nhóm C — Trạng thái, gửi lại và xử lý đồng thời

13. **Chưa thu không được hoàn:** Nếu chỉ có giữ hạn mức 200.000 đồng và chưa thu, yêu cầu hủy không tạo giao dịch hoàn tiền 200.000 đồng; hệ thống đi theo luồng giải phóng giữ hạn mức.
14. **Một nhánh chưa rõ:** Khi thẻ QH-01 thành công và ví đang xử lý, đầu yêu cầu không báo đã hoàn đủ; số 136.500 đồng vẫn chiếm chỗ và hiển thị riêng.
15. **Gửi lại cùng yêu cầu:** Khi khách hoặc nhân viên gửi lại khóa QH-01 với cùng nội dung, hệ thống trả trạng thái hiện có, không tạo thêm quyền hay giao dịch chuyển tiền.
16. **Cùng khóa khác nội dung:** Nếu dùng khóa QH-01 nhưng đổi số tiền hoặc đích hoàn, hệ thống báo xung đột; không âm thầm thay nội dung yêu cầu đã thực hiện.
17. **Thông báo lặp:** Hai thông báo cùng giao dịch hoàn thành công chỉ tăng số đã hoàn một lần, kể cả khi mã sự kiện bên ngoài khác nhau nhưng cùng định danh giao dịch tiền.
18. **Hai yêu cầu tranh một quyền:** Với quyền hoàn còn lại 80.000 đồng, hai yêu cầu độc lập cùng xin 60.000 đồng không được cùng chiếm đủ; kết quả cuối cùng phải có tổng thành công và chiếm chỗ không quá 80.000 đồng.
19. **Không giải phóng khi chỉ hết thời gian chờ:** Khi lần gọi hoàn chưa rõ kết quả, việc ứng dụng hết thời gian chờ không làm số tiền tự trở lại khả dụng để tạo giao dịch hoàn mới.
20. **Thất bại xác định:** Khi có bằng chứng nhánh hoàn thất bại và không thể phát sinh chuyển tiền về sau theo hợp đồng xử lý, hệ thống giải phóng đúng phần chiếm chỗ; nhánh thành công khác không bị đảo ngược.

### Nhóm D — Ngoại lệ và truy vết

21. **Thu muộn sau hủy:** Khoản thu của đơn đã hủy được ghi nhận và chuyển ngoại lệ rõ ràng; không tự mở lại đơn, cấp lại tồn hoặc chuyển tiền sang đơn của người khác.
22. **Thay đổi nhóm giao:** Khi L3 chuyển khỏi G1 sau lúc chốt thu, xem lịch sử vẫn thấy A03 và A07 thuộc phiên bản G1 ban đầu; điều chỉnh mới có tham chiếu, không sửa ngược lịch sử.
23. **Thu thật nhưng thiếu đích:** Khoản thu đã xác minh mà chưa tìm thấy đơn vẫn có trong tổng tiền chờ phân bổ, không bị mất khỏi báo cáo và không được gán ngẫu nhiên vào dòng còn dư.
24. **Đối chiếu cuối:** Sau khi QH-01 và QH-02 hoàn tất, tổng theo nguồn và theo đối tượng của DH-2401 đều cho đã hoàn 293.000 đồng và tiền ròng 998.000 đồng; có thể mở từng số tổng để thấy các bản ghi tạo nên nó.

## Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân / hệ quả thực tế | Cách sửa cụ thể |
|---|---|---|
| Chỉ lưu tổng đầu đơn và mỗi dòng có một mã thanh toán | Thiếu quan hệ phân bổ nhiều-nhiều; nguồn mới ghi đè nguồn cũ, không giải thích được hoàn một phần | Tách khoản thu và phân bổ thu. Với L1 của DH-2401, lưu cả A01/ví 243.000 và A04/thẻ 243.000 thay vì chọn một mã đại diện |
| Gắn đích bằng mã sản phẩm hoặc cộng cả nhóm cha và dòng con | Nhầm hai dòng cùng mã nhưng khác ưu đãi; tổng thu bị phóng đại khi cộng thêm tiền hàng nhóm | Dùng mã dòng ổn định, chọn một hạt ghi cho mỗi thành phần. G1/tiền hàng 621.000 chỉ là tổng suy ra; chỉ G1/phí giao có phân bổ riêng |
| Coi giảm giá là tiền thu hoặc lấy giá danh mục hiện tại để hoàn | Quyền lợi đã chốt bị thay đổi; có thể hoàn cả phần khách chưa từng trả | Giữ ảnh chụp giá và ưu đãi theo phiên bản. Một áo L1 hoàn tiền hàng 243.000 đồng theo giả định, không phải giá niêm yết 300.000 đồng |
| Coi giữ hạn mức là đã thu hoặc đánh dấu hoàn tất ngay khi gửi lệnh | Nhập chung các trạng thái tiền khác nhau; giao diện báo khách đã nhận dù chưa có bằng chứng | Chỉ tạo hoàn thường từ khoản thu đủ điều kiện; phần chưa thu đi theo hủy giữ. Lưu trạng thái từng nhánh, chỉ tổng hợp hoàn đủ sau khi các nhánh cần thiết thành công |
| Chỉ kiểm tra trần toàn đơn và bỏ qua tiền đang chiếm chỗ | Một phân bổ nguồn có thể âm dù tổng đơn còn dương; hai nhân viên cùng dùng một quyền | Kiểm tra đồng thời nguồn, đích, quyền và số lượng; giữ chỗ nhất quán. Quyền còn 80.000 không cho hai yêu cầu 60.000 cùng được nhận đủ |
| Dùng lại khóa nhưng cho đổi số tiền, hoặc tạo khóa mới ngay khi mất phản hồi | Không xác định được kết quả cũ ứng với nội dung nào; lần thử lại có thể tạo lần hoàn thứ hai | Gắn khóa nghiệp vụ với nội dung bất biến; cùng khóa cùng nội dung trả kết quả hiện có, khác nội dung báo xung đột; kết quả chưa rõ phải tra soát trước khi thực hiện nhánh mới |
| Xóa phân bổ cũ khi sửa lỗi hoặc đổi thành viên nhóm hồi tố | Khoản hoàn mất nguồn tham chiếu; báo cáo quá khứ đổi dù không có quyết định điều chỉnh | Lưu điều chỉnh giảm/tăng có tham chiếu và phiên bản. Chuyển L3 sang chuyến mới không được sửa A03/A07 để làm mất lịch sử phí G1 ban đầu |
| Trộn tiền hoàn khách, phí nguồn và chuyển tiền người bán | Nhầm các góc nhìn tiền; phí cổng có thể bị trừ vào quyền khách mà không có chính sách | Tách các dòng đối chiếu. Trần hoàn khách dựa trên tiền đã thu và quyền được duyệt; chi phí cổng và tiền chuyển người bán có báo cáo riêng, chỉ thu khách khi có nghĩa vụ hợp lệ rõ ràng |

Cách phát hiện nhanh nhất là chọn một đồng tiền bất kỳ trong báo cáo: lần ngược xem nó được thu ở giao dịch nào, cấp cho nghĩa vụ nào và nếu đã hoàn thì do quyết định nào. Nếu phải trả lời bằng “hệ thống chia tự động” mà không chỉ ra được bản phân bổ, dữ liệu chưa đủ để vận hành đáng tin cậy.

## Bài thực hành

Bốn bài sau độc lập với nhau và độc lập với DH-2401, sắp từ tính phân bổ đến xung đột và thiết kế luồng ngoại lệ. Đơn vị là đồng; mọi khoản thu nêu là thu thành công, cùng tiền tệ và chưa có ngoại lệ ngoài đề. Tự lập bảng trước khi mở phần đối chiếu.

### Bài 1 — Hoàn một phần qua hai nguồn

Một đơn có L1 gồm hai sản phẩm, tiền hàng thực trả cả dòng 360.000 đồng; L2 gồm một sản phẩm thực trả 240.000 đồng; phí giao G1 là 20.000 đồng. Tổng phải trả 620.000 đồng. Các đơn vị L1 có giá thực trả bằng nhau.

Ví thu 200.000 đồng, được phân bổ L1 là 120.000 đồng, L2 là 60.000 đồng và phí G1 là 20.000 đồng. Thẻ thu 420.000 đồng, được phân bổ L1 là 240.000 đồng và L2 là 180.000 đồng. Chính sách hoàn về nguồn gốc theo tỷ trọng đã phân bổ; trả một phần không hoàn phí giao và giữ nguyên ưu đãi của phần hàng còn lại.

Khách được duyệt trả một sản phẩm L1. Hãy xác định:

1. Quyền hoàn tiền hàng, tiền về ví và tiền về thẻ.
2. Số tiền ròng theo từng nguồn sau khi cả hai nhánh hoàn thành công.
3. Số tiền ròng theo dòng và phí; chứng minh tổng hai chiều khớp nhau.
4. Trạng thái tổng hợp nếu nhánh thẻ thành công nhưng ví chưa rõ kết quả.

<details>
<summary>Tự đối chiếu bài 1</summary>

Mỗi sản phẩm L1 thực trả 360.000/2 = 180.000 đồng. Ví thanh toán 1/3 L1 nên hoàn 60.000 đồng; thẻ thanh toán 2/3 nên hoàn 120.000 đồng. Không hoàn phí giao.

Sau khi cả hai nhánh thành công: ví ròng 200.000 − 60.000 = 140.000 đồng; thẻ ròng 420.000 − 120.000 = 300.000 đồng; tổng ròng 440.000 đồng.

Theo đích: L1 còn 180.000, L2 còn 240.000, phí G1 còn 20.000 đồng; tổng 440.000 đồng. Tổng thu 620.000 trừ tổng hoàn 180.000 cũng bằng 440.000 đồng.

Nếu thẻ thành công nhưng ví chưa rõ: đã hoàn thành công 120.000, đang chiếm chỗ 60.000 đồng; yêu cầu đang hoàn một phần, chưa hoàn tất. Không tạo lại nhánh thẻ và không cho sử dụng lại 60.000 đồng đang chiếm chỗ.

</details>

### Bài 2 — Hai người cùng thao tác một quyền hoàn

Một dòng có phân bổ thu thành công 150.000 đồng. Đã hoàn thành công 50.000 đồng; một yêu cầu cũ đang chiếm chỗ 40.000 đồng. Quyền hoàn được duyệt ban đầu của dòng là 150.000 đồng và chưa bị điều chỉnh. Hai nhân viên cùng gửi hai yêu cầu **khác nhau**, mỗi yêu cầu 40.000 đồng. Không cho phép duyệt một phần tự động: mỗi yêu cầu mới phải được nhận đủ hoặc bị từ chối.

1. Trước khi hai yêu cầu mới đến, dung lượng nguồn và quyền còn lại có thể dành cho hoàn là bao nhiêu?
2. Có thể nhận cả hai yêu cầu không? Nêu một kết quả hợp lệ.
3. Nếu yêu cầu cũ 40.000 đồng chỉ hết thời gian chờ nhưng chưa biết kết quả, có được giải phóng chỗ không?
4. Nếu sau đó có bằng chứng xác định yêu cầu cũ thất bại không thể chuyển tiền về sau, số khả dụng thay đổi thế nào trong kết quả đã chọn?

<details>
<summary>Tự đối chiếu bài 2</summary>

Ban đầu: 150.000 − 50.000 − 40.000 = 60.000 đồng. Cả dung lượng nguồn và quyền còn lại đều bằng 60.000 đồng trong dữ kiện này.

Không thể nhận cả hai yêu cầu mới vì sẽ chiếm thêm 80.000 đồng. Một kết quả hợp lệ là yêu cầu A chiếm 40.000 đồng, yêu cầu B bị từ chối do chỉ còn 20.000 đồng. Không tự giảm B xuống 20.000 vì đề không cho duyệt một phần. Nếu B thắng trước thì đảo tên A/B nhưng các số giống nhau.

Hết thời gian chờ đơn thuần không giải phóng 40.000 đồng cũ. Trong kết quả A được nhận, tổng đã hoàn và chiếm chỗ là 50.000 + 40.000 cũ + 40.000 mới = 130.000 đồng; còn 20.000 đồng.

Khi yêu cầu cũ được xác nhận thất bại dứt điểm, giải phóng đúng 40.000 đồng đó. Nếu A vẫn đang xử lý và không có thay đổi khác, số khả dụng là 150.000 − 50.000 − 40.000 của A = 60.000 đồng. Việc đó không tự động nhận lại B; B cần một quyết định/yêu cầu hợp lệ theo luồng đã định.

</details>

### Bài 3 — Sửa bảng bị đếm trùng và tìm khoản chưa xác định đích

Một đơn có tiền hàng L1 là 80.000 đồng, L2 là 120.000 đồng; phí giao nhóm G1 gồm cả hai dòng là 10.000 đồng. Một khoản thu C1 thành công 210.000 đồng. Bảng “phân bổ đang có hiệu lực” do một bản thiết kế đề xuất gồm:

| Bản ghi | Đích/thành phần | Số tiền |
|---|---|---:|
| A1 | L1/tiền hàng | 80.000 |
| A2 | L2/tiền hàng | 120.000 |
| A3 | G1/tiền hàng | 200.000 |
| A4 | G1/phí giao | 10.000 |

Ngoài ra, có một giao dịch C2 thu thành công 30.000 đồng nhưng chưa tìm được đơn tương ứng. C2 không thuộc đơn trên theo bất kỳ bằng chứng nào hiện có.

1. Bảng của C1 sai ở đâu? Viết bảng khái niệm đúng nếu chọn hạt ghi tiền hàng theo dòng.
2. Nếu khách được duyệt hoàn 5.000 đồng phí G1, khoản hoàn liên kết tới đâu?
3. Đưa C2 vào đâu và có được dùng C2 để “bù” vào bảng C1 không?
4. Trong phạm vi hai giao dịch, sau khi hoàn phí 5.000 đồng thành công, hãy đối chiếu tiền đã thu, đã hoàn, tiền ròng gắn đơn và tiền chờ xác định đích.

<details>
<summary>Tự đối chiếu bài 3</summary>

Bảng sai vì A3 đếm lại tiền hàng đã có ở A1 và A2. Tổng đề xuất 410.000 đồng vượt C1 210.000 đồng. Với hạt tiền hàng theo dòng, giữ phân bổ L1 80.000, L2 120.000 và G1/phí giao 10.000 đồng; G1/tiền hàng 200.000 chỉ là tổng suy ra, không phải phân bổ thu cộng thêm.

Hoàn phí 5.000 đồng phải tham chiếu A4 cùng quyền hoàn phí đã được duyệt. Không lấy nguồn từ A1 hoặc A2 chỉ vì hai dòng cùng nhóm G1.

C2 ở ngoại lệ đã thu, chờ xác định đích với đủ tham chiếu giao dịch và lý do. Không gán vào đơn trên để làm khớp số. Không che giấu C2 bằng cách không ghi nhận giao dịch đã xác minh.

Trong phạm vi cả hai giao dịch: thu 210.000 + 30.000 = 240.000 đồng; đã hoàn 5.000; tiền ròng toàn phạm vi 235.000 đồng. Tiền ròng gắn đơn là 210.000 − 5.000 = 205.000 đồng; tiền chờ xác định đích vẫn là 30.000 đồng. 205.000 + 30.000 = 235.000 đồng. Chỉ sau khi xác minh được C2 mới quyết định đích hoặc luồng hoàn ngoại lệ của nó.

</details>

### Bài 4 — Thu muộn ở đơn không giữ được sản phẩm cuối

Sản phẩm P chỉ còn một đơn vị. Đơn O-A giữ tồn thành công; đơn O-B không giữ được và đã bị hủy theo chính sách không nhận chờ hàng. Hai đơn có danh tính và khách mua khác nhau. Sau đó nhận hai thông báo E1, E2 khác mã sự kiện nhưng cùng tham chiếu khoản thu `C-B-01` của O-B: 500.000 đồng tiền hàng và 20.000 đồng phí giao, đã thu thành công. Đích và tiền tệ đã xác minh; không có khoản thu nào khác của O-B.

Chính sách giả định của ca này cho hoàn toàn bộ 520.000 đồng về chính nguồn C-B-01, không phục hồi đơn hay chuyển tiền sang O-A. Quyết định Q-B chốt quyền hàng 500.000 và quyền phí 20.000 đồng. Nguồn thanh toán hỗ trợ một lệnh hoàn chứa hai phân bổ nội bộ. Một nhân viên gửi Q-B rồi mất phản hồi; hiện chưa xác định giao dịch hoàn có thành công không.

Hãy bàn giao: (1) bảng đối tượng và liên kết tối thiểu từ khoản thu đến hai thành phần tiền và quyền Q-B; (2) bảng số dư sau khi tiếp nhận thu, sau khi gửi hoàn và sau khi nhận thành công; (3) quy tắc xử lý E2 và thao tác gửi lại Q-B; (4) ba tiêu chí Given–When–Then kiểm tra không cấp nhầm hàng, không ghi trùng thu và không hoàn trùng.

<details>
<summary>Tự đối chiếu bài 4</summary>

**Liên kết:** Chỉ có một C-B-01 thu 520.000 đồng. Hai phân bổ thu gắn đúng O-B: AB-H cho tiền hàng 500.000 và AB-P cho phí 20.000 đồng, cùng phiên bản nghĩa vụ đã xác minh. Q-B chứa hai quyền tương ứng. Lệnh hoàn RB có hai phân bổ nối Q-B/tiền hàng → AB-H → C-B-01 và Q-B/phí → AB-P → C-B-01. Các bản này không chuyển quyền nhận hàng hoặc thay trạng thái giữ tồn.

| Mốc | Đã thu | Hoàn thành công | Đang chiếm chỗ hoàn | Nguồn còn khả dụng | Quyền Q-B chưa dùng |
|---|---:|---:|---:|---:|---:|
| Tiếp nhận C-B-01 và duyệt Q-B, chưa gửi hoàn | 520.000 | 0 | 0 | 520.000 | 520.000 |
| Đã gửi RB, kết quả chưa rõ | 520.000 | 0 | 520.000 | 0 | 0 |
| Xác minh RB thành công toàn bộ | 520.000 | 520.000 | 0 | 0 | 0 |

Ở mốc chưa rõ, tiền ròng theo giao dịch **đã thành công** vẫn 520.000 đồng, nhưng toàn bộ đã bị giữ cho hoàn; không được gọi đây là số có thể hoàn thêm. Ở mốc cuối, tiền ròng là 0. Theo thành phần, hàng hoàn 500.000 và phí hoàn 20.000 đồng, tổng đúng 520.000.

E2 được ghi là lần nhận thông báo bổ sung của giao dịch đã có, không tạo C-B-01 thứ hai. Gửi lại Q-B cùng nội dung trả trạng thái RB hiện có; nếu cần thử lại ở tầng tích hợp thì vẫn phải bảo đảm không thực hiện tiền lần hai theo hợp đồng chống lặp và kết quả tra soát. Không giải phóng chỗ do mất phản hồi.

Ba tiêu chí nghiệm thu:

1. **Given** O-B bị hủy vì không giữ được tồn, **When** C-B-01 về thành công, **Then** ghi thu ngoại lệ và luồng hoàn O-B; O-A vẫn giữ một đơn vị, O-B không có giữ tồn mới và không được hứa giao.
2. **Given** E1 đã tạo C-B-01, **When** nhận E2 khác mã sự kiện nhưng cùng định danh giao dịch tiền, **Then** tổng thu O-B vẫn 520.000 đồng và mỗi phân bổ AB-H/AB-P chỉ được ghi nhận một lần.
3. **Given** RB chưa rõ kết quả và chiếm 520.000 đồng, **When** gửi lại Q-B cùng nội dung, **Then** không tạo thêm chuyển tiền, số chiếm chỗ vẫn 520.000; khi kết quả thành công lặp đến, tổng hoàn chỉ tăng một lần lên 520.000.

Thiết kế này tách quyền nhận hàng khỏi việc tiền đã về: khoản thu phải được giải quyết minh bạch, nhưng không thể làm xuất hiện thêm đơn vị tồn cuối cùng.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao một mã khoản thu trên dòng hàng chưa đủ khi khách dùng ví và thẻ cho cùng dòng?
2. Khác nhau thế nào giữa “nguồn còn tiền để hoàn” và “quyền hoàn còn lại”?
3. Vì sao giảm giá 10.000 đồng không mặc nhiên là 10.000 đồng tiền mặt được hoàn?
4. Điều gì có thể xảy ra nếu cùng cộng tiền hàng nhóm giao và tiền hàng các dòng con?
5. Vì sao ứng dụng hết thời gian chờ không đủ để giải phóng chỗ cho khoản hoàn đang xử lý?
6. Vì sao chỉ kiểm tra tổng tiền toàn đơn đúng vẫn chưa chứng minh bảng làm tròn hợp lệ?
7. Khi nhóm giao đổi thành viên, điều gì phải giữ để giải thích lại phí đã thu trong quá khứ?

<details>
<summary>Đáp án gợi ý câu hỏi tự kiểm tra 1–7</summary>

1. **Vì một dòng có thể nhận nhiều nguồn, một nguồn có thể trả nhiều dòng.** Cần bản phân bổ nối nguồn–đích–thành phần–số tiền; một mã duy nhất làm mất ít nhất một nguồn hoặc không chỉ ra nguồn đó đã trả bao nhiêu.
2. **Nguồn khả dụng là giới hạn từ tiền đã thu; quyền còn lại là giới hạn từ quyết định cho hoàn.** Cả hai đều trừ đã hoàn và đang chiếm chỗ theo phạm vi tương ứng. Có tiền chưa chứng minh có quyền, còn có quyền không cho phép hoàn từ khoản chưa thu.
3. **Giảm giá làm giảm nghĩa vụ, không tạo khoản thu.** Hoàn tiền hàng dựa trên thực trả đã chốt và chính sách áp dụng. Khôi phục mã hoặc điểm, nếu có, là quyền lợi khác phải được đặc tả riêng.
4. **Cùng một đồng bị đếm hai lần.** Nếu tiền hàng đã ghi ở dòng, tiền hàng nhóm chỉ là tổng hợp; phí nhóm vẫn có thể là thành phần phân bổ riêng mà không trùng tiền hàng.
5. **Vì mất phản hồi không chứng minh giao dịch sẽ không chuyển tiền.** Giải phóng chỗ rồi hoàn lại có thể khiến hai lần cùng thành công. Phải giữ chỗ, tra soát và chỉ giải phóng theo bằng chứng thất bại xác định của hợp đồng xử lý.
6. **Vì tổng toàn đơn có thể đúng nhưng một nguồn bị hoàn vượt và nguồn khác còn dư.** Cần đồng thời kiểm tra tổng từng suất/dòng, tổng từng nguồn, tổng lũy kế và thứ tự phân phối số lẻ ổn định.
7. **Giữ phiên bản nhóm, thành phần phí và phân bổ gốc cùng các điều chỉnh có tham chiếu.** Nếu chỉ đọc thành viên nhóm hiện tại, hệ thống có thể gán phí cũ sang chuyến mới và làm thay đổi lời giải thích lịch sử.

</details>

## Checklist nghiệm thu

- [ ] Mỗi khoản thu có định danh chống trùng đúng phạm vi nguồn/tài khoản, tiền tệ và bằng chứng trạng thái thành công.
- [ ] Mỗi phân bổ chỉ đến dòng hoặc nhóm thuộc đúng đơn, có loại thành phần và phiên bản nghĩa vụ xác định.
- [ ] Hạt ghi tiền hàng/phí đã chốt; cộng tổng không đếm lại nhóm cha và dòng con.
- [ ] Tổng phân bổ có hiệu lực cộng tiền chờ xác định đích bằng từng khoản thu thành công.
- [ ] Quyền hoàn từng phần dùng thực trả và chính sách đã chốt, không dùng giá danh mục mới hoặc biến giảm giá thành tiền thu.
- [ ] Mỗi phân bổ hoàn nối đủ quyền được duyệt, phân bổ thu gốc, đích và khoản thu gốc.
- [ ] Trần hoàn kiểm tra cả nguồn, quyền, thành phần và lượng được duyệt; số đã hoàn và đang chiếm chỗ đều được trừ đúng một lần.
- [ ] Kiểm thử đồng thời chứng minh hai yêu cầu khác nhau không cùng sử dụng hết một quyền còn lại.
- [ ] Gửi lại cùng khóa/cùng nội dung trả kết quả hiện có; cùng khóa/khác nội dung báo xung đột; thông báo lặp không tăng tiền lần nữa.
- [ ] Kết quả hoàn chưa rõ giữ chỗ và trạng thái từng nhánh; đầu yêu cầu không báo hoàn đủ khi còn nhánh chưa xong.
- [ ] Trả nhiều lần và làm tròn bảo toàn cả tổng từng suất, tổng theo nguồn và tổng lũy kế; phí hoàn riêng không đổi số lượng trả hàng.
- [ ] Đối chiếu theo nguồn, đích và yêu cầu dùng cùng mốc cắt; lịch sử nhóm/điều chỉnh và tham chiếu tra soát còn nguyên, thông tin nguồn hiển thị theo quyền.

## Ghi nhớ khi phân tích một yêu cầu mới

Trước một thay đổi như đặt hàng gửi lại, hủy một nhóm, trả một sản phẩm hay hoàn một phần phí giao, hãy lần theo chuỗi sau:

```text
Đối tượng và phiên bản nghĩa vụ
→ giá trị khách thực trả sau ưu đãi
→ khoản thu thành công đã cấp tiền cho giá trị đó
→ quyền hoàn được duyệt theo đúng lý do
→ trừ đã hoàn và đang chiếm chỗ
→ phân bổ hoàn về nguồn gốc
→ kết quả từng nhánh và đối chiếu hai chiều
```

Một thiết kế đạt yêu cầu không chỉ cho tổng cuối cùng đúng. Nó phải cho biết **đúng tiền nào, đúng dòng hoặc nhóm nào, đúng thành phần nào, đúng quyền nào và đúng trạng thái nào** tạo nên tổng đó. Khi chuỗi liên kết này đầy đủ, việc hoàn từng phần có thể được giải thích, kiểm thử và vận hành mà không phải tính lại thủ công toàn bộ đơn hàng.

## Tài liệu tham khảo

Các nguồn sau dùng để kiểm chứng khái niệm và ràng buộc giao dịch của nhà cung cấp; mô hình dòng/nhóm, chính sách chia nguồn, giả định ưu đãi và số liệu bài học là thiết kế minh họa, không được suy thành chính sách bắt buộc của mọi hệ thống.

1. [Stripe Docs — Refund and cancel payments](https://docs.stripe.com/refunds). Tra cứu hoàn từng phần, giới hạn tổng hoàn theo khoản thu gốc và phân biệt hoàn khoản đã thu với hủy khoản chưa thu.
2. [Stripe API — Idempotent requests](https://docs.stripe.com/api/idempotent_requests). Tra cứu cách nhận biết lần gọi lại, trả kết quả đã lưu và phát hiện nội dung khác nhau dùng cùng khóa; cơ chế này không thay thế sổ quyền hoàn nội bộ lâu dài.
3. [PayPal Developer — Refund a payment](https://developer.paypal.com/checkout/refund-payment). Tra cứu liên kết hoàn với capture ID gốc, lịch sử hoàn lũy kế, tra trạng thái và kiểm soát hoàn vượt số còn lại.
4. [Adyen Docs — Split refunds](https://docs.adyen.com/platforms/online-payments/split-transactions/split-refunds). Tra cứu tham chiếu và chỉ dẫn phân chia khi hoàn trên nền tảng. Đây là phân chia giữa các tài khoản số dư của nền tảng, không phải quy tắc chia ví/thẻ của khách trong ví dụ DH-2401.
