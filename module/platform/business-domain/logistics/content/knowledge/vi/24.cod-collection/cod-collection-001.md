# Phân biệt tiền hàng thu hộ, phí vận chuyển và khoản thu thêm

> **Trọng tâm bài học:** Tách tiền hàng giữ hộ, phí vận chuyển và từng khoản thu thêm theo người trả, người hưởng, phạm vi thu và bằng chứng. **Nguyên tắc cốt lõi:** Tổng tiền đúng chưa chứng minh thu đúng; mỗi khoản phải truy được từ chỉ dẫn hợp lệ qua lần giao, giao dịch thực thu, bàn giao tiền đến quyết toán, không thu lặp hay tự bù chênh lệch.

## Mục tiêu học tập

- Phân loại một chỉ dẫn thu thành tiền hàng, phí vận chuyển và khoản thu thêm, xác định người trả và người hưởng từng khoản.
- Phân bổ nghĩa vụ thu giữa đơn hàng, kiện hàng, vận đơn và lần giao mà không nhân đôi phí thu một lần.
- Tính số phải thu tại cửa, số thực thu, số phải nộp tiền mặt và số chuyển trả người bán theo cùng phạm vi đối soát.
- Kiểm chứng quy tắc chuyển trạng thái bằng nhật ký quét mã, bằng chứng giao hàng và bảng kê thu hộ được phép truy cập.
- Viết tiêu chí nghiệm thu cho giao một phần, quét trùng, mất kết nối, thông điệp sai thứ tự và lệch tiền thu hộ.

Trong giao nhận, câu “thu của khách 580.000 đồng” chưa đủ để vận hành hoặc đối soát. Cần biết trong đó bao nhiêu là tiền hàng giữ hộ người bán, bao nhiêu là phí vận chuyển, bao nhiêu là khoản bổ sung đã được chấp thuận; ai phải trả, ai được hưởng và tiền thực tế đã ở đâu. Nhầm các lớp này có thể khiến nhân viên giao hàng thu hai lần, người bán nhận thiếu hoặc hệ thống báo lệch tiền dù tổng thu đúng.

Bài học tập trung vào cách phân tích các khoản tiền trong luồng logistics, từ nhận chỉ dẫn thu, chia kiện, giao hàng đến bàn giao tiền và quyết toán. Các số liệu là tình huống giả định phục vụ học tập. Cách tính phí và cách phân chia quyền lợi phải được cấu hình theo thỏa thuận thực tế, không coi ví dụ là quy định áp dụng cho mọi đơn vị.

## 1. Ba nhóm tiền cần tách ngay từ đầu

### 1.1. Tiền hàng thu hộ

Tiền hàng thu hộ là phần tiền người nhận phải trả cho hàng hóa, được đơn vị giao nhận thu thay người có quyền nhận tiền theo chỉ dẫn hợp lệ. Trong ví dụ thông thường, người có quyền nhận là người bán. Đơn vị vận chuyển giữ và chuyển trả khoản này, không mặc nhiên được coi toàn bộ tiền thu hộ là doanh thu vận chuyển.

Số tiền này phải phản ánh phần hàng được phép thu tại lần giao đang xét, sau khi áp dụng những điều chỉnh hợp lệ như trả trước, giảm giá hoặc loại bỏ phần hàng không giao. Nhân viên giao hàng không tự giảm tiền hàng vì hàng giao chậm hay tự tăng tiền hàng để bù chi phí đi lại.

Cần đặc biệt cẩn thận với tên trường `COD`. Một hệ thống có thể dùng từ này cho riêng tiền hàng; hệ thống khác dùng cho toàn bộ số tiền người giao phải thu. BA phải xác nhận ý nghĩa và đơn vị tiền của trường với từng bên tích hợp. Không ánh xạ hai trường chỉ vì cùng mang tên `cod_amount`.

### 1.2. Phí vận chuyển

Phí vận chuyển là khoản phải trả cho dịch vụ vận chuyển theo thỏa thuận. Người chịu phí có thể là người bán, người nhận hoặc hai bên cùng chịu theo phần được xác định trước.

Việc một khoản phí tồn tại không có nghĩa người nhận phải trả khoản đó tại cửa. Ví dụ:

- Người bán chịu phí và thanh toán cuối kỳ: nhân viên giao không thu phí vận chuyển từ người nhận.
- Người nhận chịu phí và chưa trả trước: nhân viên thu phần phí được giao thu cùng với tiền hàng.
- Phí đã thanh toán trước bằng kênh đã được xác nhận: không thu lại ở lần giao.
- Người bán chịu phí nhưng thỏa thuận khấu trừ từ tiền hàng thu hộ: đây là cách quyết toán với người bán, không phải căn cứ tăng số tiền thu người nhận.

Phải phân biệt **phí vận chuyển đã được tính**, **phí phải thu người nhận trong lần này** và **phí bị khấu trừ khi chuyển tiền cho người bán**. Ba số này có thể khác nhau.

### 1.3. Khoản thu thêm

Khoản thu thêm là khoản nằm ngoài tiền hàng và phí vận chuyển chính đã được tách ở trên, nhưng có căn cứ, người chịu khoản thu và quyền thu rõ ràng. Ví dụ giả định là phí đóng gói bổ sung theo yêu cầu được chấp thuận, hoặc khoản dịch vụ phát sinh được xác nhận sau khi thay đổi điểm giao.

“Thu thêm” không phải một mã lý do cho mọi chênh lệch. Mỗi khoản phải trả lời được:

1. Dịch vụ hoặc sự kiện nào làm phát sinh khoản tiền?
2. Đơn vị nào có quyền hưởng khoản này?
3. Ai chịu tiền và ai có quyền phê duyệt?
4. Thu vào lần nào, theo kiện, vận đơn hay cả đơn hàng?
5. Đã thu hoặc thanh toán trước chưa?
6. Bằng chứng và phiên bản chỉ dẫn thu ở đâu?

Một khoản chưa được chấp thuận theo quy trình không được tự động cộng vào số tiền người giao yêu cầu khách trả. Phí dịch vụ thu hộ mà người bán phải chịu cũng không tự biến thành “phụ phí người nhận”.

### 1.4. Bảng so sánh theo bản chất nghiệp vụ

| Tiêu chí | Tiền hàng thu hộ | Phí vận chuyển | Khoản thu thêm |
|---|---|---|---|
| Căn cứ | Hàng hóa được phép thu tiền theo chỉ dẫn của người có thẩm quyền | Dịch vụ vận chuyển và thỏa thuận phí | Dịch vụ hoặc thay đổi được phép phát sinh khoản thu riêng |
| Người thường được hưởng | Người bán hoặc bên nhận tiền được chỉ định | Bên cung cấp dịch vụ vận chuyển | Bên được xác định ở từng loại khoản thu |
| Có nhất thiết thu từ người nhận? | Chỉ phần còn phải thu, chưa trả trước | Không; tùy bên chịu phí và trạng thái thanh toán | Không; tùy người chịu và phê duyệt |
| Khi giao một phần | Chỉ thu phần hàng được phép giao và thu, theo quy tắc phân bổ | Theo quy tắc phí đã thỏa thuận, không suy ra từ tỷ lệ tiền hàng | Theo phạm vi và điều kiện phát sinh được duyệt |
| Khi đối soát | Tạo nghĩa vụ chuyển trả bên hưởng tiền hàng | Ghi nhận phải thu, đã thu, khấu trừ hoặc đã thanh toán | Đối soát riêng theo loại khoản và bên hưởng |
| Sai lầm điển hình | Coi tiền giữ hộ là tiền của nhà vận chuyển | Thu lại khoản người bán đã chịu | Thu khoản không có căn cứ hoặc thu lặp mỗi lần giao |

Giảm giá tiền hàng không phải phí âm tùy tiện. Tiền đặt cọc người bán đã nhận cũng không phải tiền nhân viên giao đã thu. Tiền khách đưa dư chưa được xử lý không phải doanh thu. Mỗi trường hợp cần một loại điều chỉnh và luồng xử lý riêng.

## 2. Tách đối tượng giao hàng khỏi đối tượng thu tiền

### 2.1. Đơn hàng, kiện hàng, vận đơn và lần giao

- **Đơn hàng** thể hiện giao dịch mua hàng và danh sách hàng hóa. Một đơn có thể được chia làm nhiều phần để giao.
- **Kiện hàng** là đơn vị vật lý được đóng gói và quét mã. Một đơn có thể có nhiều kiện.
- **Vận đơn** là hồ sơ vận chuyển theo mô hình của doanh nghiệp. Quan hệ với đơn và kiện cần được mô tả rõ, không mặc định luôn là một-một.
- **Lần giao** là một lần thực hiện giao tới người nhận. Một kiện có thể trải qua nhiều lần giao, trong đó có lần thất bại hoặc giao lại.

Tiền hàng có thể được phân bổ từ dòng hàng trong đơn sang các kiện. Phí vận chuyển có thể áp dụng cho cả vận đơn. Một khoản thu thêm có thể chỉ gắn với một yêu cầu đóng gói của một kiện. Vì vậy, sao chép toàn bộ tổng tiền của đơn vào mỗi kiện hoặc mỗi lần giao sẽ tạo thu trùng.

Ví dụ, đơn có hai kiện, tiền hàng lần lượt là 400.000 và 600.000 đồng. Phí vận chuyển 50.000 đồng được thỏa thuận thu một lần ở lần giao thành công đầu tiên. Nếu mỗi kiện đều mang chỉ dẫn “thu 1.050.000 đồng”, lỗi nằm ở phân bổ nghĩa vụ tiền, không chỉ ở màn hình hiển thị.

### 2.2. Các chiều thông tin độc lập

Một khoản tiền nên được phân tích theo các chiều sau:

| Chiều thông tin | Câu hỏi cần trả lời |
|---|---|
| Bản chất khoản tiền | Tiền hàng, phí vận chuyển hay loại thu thêm cụ thể? |
| Nguồn phát sinh | Dòng hàng, vận đơn, kiện, yêu cầu bổ sung hay điều chỉnh nào? |
| Bên phải trả | Người nhận, người bán hay bên khác được thỏa thuận? |
| Bên được hưởng | Ai có quyền nhận số tiền cuối cùng? |
| Bên thực hiện thu | Nhân viên giao, bưu cục hay kênh thanh toán được chỉ định? |
| Thời điểm phải thu | Thu ở lần giao nào, hay thanh toán theo kỳ? |
| Tình trạng tiền | Chưa thu, thu một phần, đã thu, đang giữ, đã nộp, đã chuyển trả hay đang tra soát? |
| Phương thức | Tiền mặt hoặc giao dịch điện tử đã xác nhận? |

“Người thu” không đồng nghĩa “người hưởng”. “Đã thu” không đồng nghĩa “đã nộp về bưu cục”. “Đã nộp” cũng không đồng nghĩa “đã chuyển cho người bán”.

### 2.3. Mô hình số liệu tối thiểu

Không cần dạy thiết kế cơ sở dữ liệu tổng quát, nhưng BA cần đủ thuộc tính để kiểm tra được từng khoản trong chuỗi bàn giao:

| Nhóm dữ liệu | Thuộc tính nghiệp vụ cần thể hiện |
|---|---|
| Nhận diện | Mã đơn, kiện, vận đơn, lần giao và mã khoản phải thu |
| Cấu thành | Loại khoản, số tiền, loại tiền, bên trả, bên hưởng |
| Phân bổ | Phần hàng tương ứng, phạm vi áp dụng, lần được phép thu, phần còn lại |
| Căn cứ | Chỉ dẫn của bên có thẩm quyền, báo giá hoặc thỏa thuận liên quan, thời điểm hiệu lực, phiên bản |
| Kết quả thu | Mã giao dịch thu, số tiền từng thành phần, phương thức, người thực hiện, thời điểm thực tế |
| Bằng chứng | Liên kết bằng chứng giao hàng, biên nhận thu, xác nhận thanh toán và nhật ký liên quan |
| Bàn giao | Người giao, người nhận tiền, số tiền theo phương thức, mã bảng kê, trạng thái xác nhận |
| Điều chỉnh | Khoản gốc, lý do, người duyệt, khoản đảo hoặc hoàn và dấu vết thay đổi |

Mã giao dịch thu phải nhận diện sự kiện thu, không thay thế bằng mã quét kiện. Một kiện có thể được quét nhiều lần nhưng việc quét lặp không tạo thêm quyền thu đối với cùng khoản phải thu.

### 2.4. Luồng kiểm soát nghĩa vụ và tiền thực nhận

```mermaid
flowchart TD
    A["Nhận chỉ dẫn thu có phiên bản"] --> B["Tách loại khoản, người trả và người hưởng"]
    B --> C["Phân bổ cho kiện và lần giao; giữ mã phí chung"]
    C --> D["Đối chiếu phần giao và bằng chứng giao hàng"]
    D --> E["Ghi tiền thực nhận theo từng phương thức"]
    E --> F{"Đủ căn cứ, đúng thành phần và không trùng?"}
    F -->|Có| G["Xác nhận phân bổ vào nghĩa vụ còn phải thu"]
    F -->|Không| H["Giữ bản ghi thực tế; mở ngoại lệ có người xử lý"]
    H --> I["Xác minh và điều chỉnh có phê duyệt"]
    I --> F
    G --> J["Lập bảng kê; hai bên xác nhận bàn giao tiền mặt"]
    J --> K["Đối soát quyền hưởng và khoản khấu trừ"]
    K --> L["Chuyển trả người bán và lưu dấu vết"]
```

Sơ đồ là luồng kiểm soát, không bắt buộc thông điệp phải đến theo thứ tự này. Khi bản ghi tiền đến trước bằng chứng giao, vẫn lưu sự kiện tiền nhưng chờ kiểm chứng điều kiện phân bổ; nhánh ngoại lệ không được xóa hay viết lại số thực nhận. Nhật ký quét hỗ trợ kiểm tra kiện và lần giao ở bước D, không thay thế xác nhận thanh toán ở bước E.

## 3. Từ tổng phải thu tới số thực thu và số chuyển trả

### 3.1. Số phải thu tại một lần giao

Để tránh mơ hồ, dùng các tên sau cho lần giao đang xét:

- `H`: tiền hàng còn phải thu được phân bổ cho phần hàng giao trong lần này.
- `V`: phí vận chuyển còn phải thu **từ người nhận** trong lần này.
- `T`: tổng các khoản thu thêm đã được duyệt, còn phải thu **từ người nhận** trong lần này.

Khi đó:

```text
Số phải thu người nhận tại lần giao = H + V + T
```

Các biến đều đã loại trừ phần trả trước hoặc đã thu hợp lệ được phân bổ vào chính nghĩa vụ đó. Không trừ cùng một khoản trả trước hai lần: một lần trong tiền hàng còn lại và một lần nữa khỏi tổng.

Công thức này không khẳng định phí vận chuyển của cả đơn bằng `V`. Một phần phí có thể do người bán thanh toán riêng. Nó cũng không cho phép bù trừ mọi khoản khác nhau để chỉ còn một số tổng không rõ cấu thành.

Nếu doanh nghiệp cho phép giao khi mới thu được một phần nghĩa vụ, phải có chính sách phê duyệt, cách ghi nhận còn nợ và trách nhiệm theo dõi. Nếu không có, hệ thống phải báo chưa đủ điều kiện xác nhận hoàn tất thu. Không biến chênh lệch thành giảm giá để làm khớp số.

### 3.2. Số thực thu

```text
Số thực thu đã xác nhận = Tiền mặt thực nhận + Thanh toán điện tử được xác nhận
Chênh lệch thu = Số thực thu đã xác nhận - Số phải thu tại lần giao
```

- Chênh lệch bằng 0 chưa đủ kết luận đúng: có thể thu nhầm thành phần nhưng tổng vẫn trùng.
- Chênh lệch âm phải được ghi nhận thiếu thu hoặc khoản còn phải trả theo chính sách.
- Chênh lệch dương phải vào luồng tiền thừa, tra soát và hoàn hoặc phân bổ được duyệt; không tự ghi thành phụ phí.

Người nhận nói “đã chuyển khoản” hoặc gửi ảnh chuyển tiền không thay thế cho xác nhận của kênh thanh toán mà quy trình chấp nhận. Giao dịch đang chờ phải được hiển thị là đang chờ, tránh vừa thu lại tiền mặt vừa hạch toán giao dịch điện tử thành công về sau mà không xử lý tiền thu trùng.

### 3.3. Số nộp và số chuyển trả

Đối với tiền mặt, số cần bàn giao của một nhân viên trong kỳ được xác định từ các giao dịch tiền mặt đã xác nhận thuộc trách nhiệm của họ, trừ số đã bàn giao được xác nhận trước đó và các khoản chi hoặc hoàn tiền mặt đã thực hiện, có phê duyệt và bằng chứng thuộc cùng phạm vi. Chỉ phê duyệt hoàn mà chưa chi tiền không làm giảm số tiền mặt đang giữ. Thanh toán điện tử đi thẳng vào tài khoản được chỉ định không phải tiền mặt nhân viên phải nộp.

Số chuyển cho người bán được xác định từ tiền đã thu thuộc quyền hưởng của người bán, cộng hoặc trừ các điều chỉnh hợp lệ, rồi trừ những khoản khấu trừ đã được thỏa thuận. Không lấy tổng người nhận đã trả làm số mặc nhiên chuyển cho người bán, vì tổng đó có thể gồm cả phí thuộc nhà vận chuyển.

Ngược lại, cũng không được trừ hai lần cùng một phí: đã thu trực tiếp từ người nhận cho nhà vận chuyển thì không tiếp tục khấu trừ vào tiền hàng của người bán, trừ khi đó là hai nghĩa vụ độc lập có căn cứ khác nhau.

## 4. Sản phẩm mẫu: hai kiện, hai lần giao thành công

### 4.1. Các dữ kiện đã được thống nhất

Đơn `DH-401` có hai kiện dưới vận đơn `VD-401`. Trong mô hình giả định này:

| Khoản | Số tiền | Người chịu | Người hưởng | Quy tắc thu |
|---|---:|---|---|---|
| Hàng trong kiện `K-A` | 700.000 đồng | Người nhận | Người bán | Thu khi giao thành công `K-A` |
| Hàng trong kiện `K-B` | 500.000 đồng | Người nhận | Người bán | Thu khi giao thành công `K-B` |
| Phí vận chuyển cả vận đơn | 60.000 đồng | Người nhận | Nhà vận chuyển | Thu một lần, tại lần giao thành công đầu tiên |
| Đóng gói bổ sung cho `K-A` | 20.000 đồng | Người nhận | Nhà vận chuyển | Đã được phê duyệt; thu khi giao `K-A` |
| Phí dịch vụ thu hộ | 12.000 đồng | Người bán | Nhà vận chuyển | Khấu trừ khi quyết toán, không thu từ người nhận |

Không có trả trước, giảm giá hoặc hoàn tiền. Người nhận được phép nhận từng kiện. Toàn bộ phí ở bảng là số cuối cùng theo thỏa thuận của ví dụ; không cộng thêm khoản nào khác.

### 4.2. Chỉ dẫn cho từng lần giao

| Lần giao | Phần hàng giao | Tiền hàng `H` | Phí vận chuyển `V` | Thu thêm `T` | Tổng phải thu |
|---|---|---:|---:|---:|---:|
| `LG-1` | `K-A` | 700.000 | 60.000 | 20.000 | 780.000 đồng |
| `LG-2` | `K-B` | 500.000 | 0 | 0 | 500.000 đồng |
| Cộng | Hai kiện | 1.200.000 | 60.000 | 20.000 | 1.280.000 đồng |

Khi `LG-1` hoàn tất, hệ thống phải ghi khoản phí vận chuyển 60.000 đồng đã được thu theo mã khoản phải thu của cả vận đơn. `LG-2` không được sinh lại khoản đó chỉ vì là một lần giao mới.

Nếu `LG-1` thất bại, chưa giao hàng và chưa nhận tiền, không ghi “đã thu phí vận chuyển” chỉ từ sự kiện đã xuất kho hoặc đã đến điểm giao. Khi chuyển sang lần giao khác, hệ thống phải tính lại nghĩa vụ còn hiệu lực theo chính sách, không sao chép kết quả tiền từ lần thất bại.

### 4.3. Đối soát khi cả hai kiện đã giao

Sau khi xác nhận thực thu đủ 1.280.000 đồng:

```text
Tiền hàng thuộc người bán                       1.200.000 đồng
Trừ phí dịch vụ thu hộ được phép khấu trừ           12.000 đồng
Tiền chuyển cho người bán                      1.188.000 đồng

Phí vận chuyển nhà vận chuyển được hưởng           60.000 đồng
Khoản đóng gói nhà vận chuyển được hưởng            20.000 đồng
Phí dịch vụ thu hộ nhà vận chuyển được hưởng        12.000 đồng
Tổng thuộc nhà vận chuyển                          92.000 đồng

Kiểm tra: 1.188.000 + 92.000 = 1.280.000 đồng
```

Phí dịch vụ thu hộ 12.000 đồng được chuyển từ quyền hưởng tiền hàng của người bán sang nhà vận chuyển theo thỏa thuận, không làm tăng tổng thu người nhận. Phí vận chuyển 60.000 đồng và đóng gói 20.000 đồng đã nằm trong tiền người nhận trả và thuộc nhà vận chuyển; không trừ thêm 80.000 đồng vào 1.200.000 đồng tiền hàng.

Giả sử trong tổng thực thu, 800.000 đồng là tiền mặt và 480.000 đồng là giao dịch điện tử đã được xác nhận vào tài khoản thu được chỉ định. Nhân viên phải bàn giao 800.000 đồng tiền mặt, không phải 1.280.000 đồng. Nếu bảng kê ghi đã nhận 790.000 đồng tiền mặt thì chênh lệch nộp là thiếu 10.000 đồng. Không cộng 480.000 đồng điện tử vào số tiền mặt để che chênh lệch này.

### 4.4. Nhánh độc lập: chỉ giao `K-A`, hoàn `K-B`

Xét một nhánh khác của cùng dữ kiện, không cộng dồn với kết quả hai kiện đã giao:

- `K-A` giao thành công và thu đủ 780.000 đồng.
- `K-B` không giao, được hoàn theo chỉ dẫn hợp lệ; chưa từng thu tiền hàng của kiện này.
- Không có khoản thu thêm mới được duyệt.

Khi đó tiền hàng đã thu là 700.000 đồng, không phải 1.200.000 đồng. Phần 500.000 đồng của `K-B` được hủy nghĩa vụ thu theo kết quả hoàn đã chấp nhận, không ghi thành “đã thu rồi hoàn tiền”. Khoản 60.000 đồng phí vận chuyển và 20.000 đồng đóng gói đã thu phải được xử lý theo thỏa thuận khi giao một phần; dữ kiện này giả định hai khoản vẫn có hiệu lực.

Nếu phát sinh phí hoàn do người bán chịu, khoản đó cần căn cứ riêng và đưa vào quyết toán với người bán. Không quay lại yêu cầu người nhận trả khoản phí hoàn chỉ vì đang có số điện thoại của họ. Không tự áp dụng mức phí dịch vụ thu hộ 12.000 đồng của nhánh giao đủ nếu thỏa thuận chưa xác định mức áp dụng khi giao một phần.

### 4.5. Bộ quy tắc đầu ra và lý do thiết kế

Bộ quy tắc sau áp dụng cho **nhánh giao đủ** ở 4.1–4.3. Đây là đặc tả để vận hành và nghiệm thu đối chiếu, không phải quy định chung về biểu phí.

| Mã quy tắc | Định danh và phạm vi | Kết quả chấp nhận được |
|---|---|---|
| QT-401-01 | `H-A` gắn `K-A`; `H-B` gắn `K-B`; người bán hưởng | `LG-1` phân bổ 700.000 đồng vào `H-A`; `LG-2` phân bổ 500.000 đồng vào `H-B`; không sao chép tổng 1.200.000 đồng lên mỗi kiện |
| QT-401-02 | `VC-401` gắn `VD-401`, thu một lần; nhà vận chuyển hưởng | Sau khi thu 60.000 đồng ở `LG-1`, số còn phải thu của `VC-401` bằng 0 trên mọi lần giao; một lần giao thất bại chưa nhận tiền không tất toán khoản này |
| QT-401-03 | `DG-A` gắn `K-A`, phê duyệt đóng gói; nhà vận chuyển hưởng | Chỉ dẫn `LG-1` có 20.000 đồng; `LG-2` không có khoản đóng gói; bằng chứng phê duyệt được tham chiếu thay vì sao chép dữ liệu cá nhân không cần thiết |
| QT-401-04 | `PH-401` là phí thu hộ 12.000 đồng do người bán chịu | Không xuất hiện trong tổng thu tại cửa; bảng quyết toán ghi một khoản khấu trừ 12.000 đồng và số chuyển người bán 1.188.000 đồng |
| QT-401-05 | Hai giao dịch thu hợp lệ gắn lần giao và các khoản trên | Tổng thực thu là 1.280.000 đồng; gửi lại cùng mã không tăng số thu hoặc giảm số còn lại lần nữa |
| QT-401-06 | Bảng kê sau giao đủ, tiền mặt 800.000 đồng và điện tử 480.000 đồng | Số tiền mặt phải nộp là 800.000 đồng. Nếu bên nhận xác nhận 790.000 đồng, giữ thiếu nộp 10.000 đồng mở và truy về người đang chịu trách nhiệm; chưa ghi đã nộp đủ |

Ba lựa chọn thiết kế cần giải thích khi bàn giao đặc tả:

1. **Dùng định danh nghĩa vụ chung cho phí vận chuyển:** số tiền của một phí không phụ thuộc số lần quét hoặc số lần giao. Khi giao song song, hai người phải có cơ chế xác nhận quyền thu phí chung; nếu không kiểm tra được quyền này khi ngoại tuyến thì không tự thu thêm lần hai.
2. **Tách sự kiện thực thu khỏi phân bổ và quyết toán:** có thể đã nhận tiền nhưng còn sai cấu thành hoặc thiếu bằng chứng. Giữ sự kiện trung thực giúp truy trách nhiệm và xử lý phần dư, thay vì ép tổng khớp để đóng sổ.
3. **Tách kênh tiền và quyền hưởng:** 480.000 đồng điện tử không làm giảm thiếu nộp tiền mặt bằng cách cộng chéo; 12.000 đồng khấu trừ không làm tăng tiền thu người nhận. Mỗi phép tính chỉ dùng các khoản cùng phạm vi.

Điều kiện kết thúc đầu-cuối gồm: phần hàng giao có bằng chứng, các khoản thu khớp cấu thành, số tiền mặt bàn giao đã được hai bên xác nhận, khấu trừ có căn cứ và giao dịch chuyển trả được xác nhận. Các số 1.188.000 đồng và 92.000 đồng ở 4.3 là **kết quả phân chia quyền hưởng**; chỉ đổi sang “đã chuyển trả” khi có bằng chứng chuyển tiền, không chỉ vì đã tính được số đó. Nhánh hoàn `K-B` ở 4.4 dùng nghĩa vụ và biểu phí còn hiệu lực của chính nhánh đó, không tái sử dụng kết quả giao đủ.

Để hoàn tất kịch bản chuẩn của sản phẩm mẫu, giả định quỹ xác nhận nhận đủ 800.000 đồng tiền mặt và kênh điện tử đã xác nhận 480.000 đồng như trên, sau đó giao dịch chuyển trả 1.188.000 đồng cho đúng người bán được xác nhận. Khi đó số tiền mặt nhân viên còn phải nộp bằng 0, nghĩa vụ chuyển trả đã hoàn thành, nhà vận chuyển giữ phần được hưởng 92.000 đồng; tổng phân chia vẫn bằng 1.280.000 đồng. Nhánh quỹ chỉ nhận 790.000 đồng ở 4.3 là ngoại lệ độc lập với kết thúc chuẩn này: thiếu nộp 10.000 đồng phải còn mở, không được dùng giả định nhận đủ để đóng hộ.

## 5. Quy tắc vận hành khi dữ liệu không đi theo luồng lý tưởng

### 5.1. Quét trùng không được tạo thu trùng

Quét kiện tại kho, lên xe, đến điểm giao và giao thành công là các sự kiện vật lý. Mỗi sự kiện có thể hỗ trợ xác định tiến trình nhưng không tự chứng minh số tiền thực nhận.

Khi một sự kiện thu đã được tiếp nhận, gửi lại cùng mã giao dịch do ứng dụng thử lại phải trả về kết quả đã có, không cộng thêm tiền lần nữa. Nếu hai giao dịch khác mã cùng khai đã thu toàn bộ một nghĩa vụ, hệ thống phải kiểm tra phần còn phải thu, dấu hiệu thu trùng và căn cứ giao dịch, không chỉ kiểm tra trùng mã kỹ thuật.

Dấu hiệu cần cảnh báo là tổng đã phân bổ vào một nghĩa vụ vượt số được duyệt. Tiền thực tế có thể bị thu dư; hệ thống vẫn phải ghi nhận trung thực giao dịch có bằng chứng và đưa phần dư vào xử lý, thay vì xóa bớt tiền thu để làm đẹp bảng kê.

### 5.2. Mất kết nối và đồng bộ muộn

Chỉ dẫn thu lưu trên thiết bị cần có phiên bản và thời điểm hiệu lực. Khi mất kết nối, phạm vi được phép thu phải được quy định trước, chẳng hạn chỉ thu theo chỉ dẫn còn hiệu lực đã tải, không tự thêm khoản mới.

Nếu có bằng chứng nhân viên đã nhận tiền mặt khi ngoại tuyến, bản ghi cục bộ phải giữ rõ số tiền, thành phần, người thực hiện và thời điểm thực tế. Trạng thái có thể là “đã ghi nhận trên thiết bị, chờ đồng bộ”, chưa được hiểu là đã vào bảng kê trung tâm hoặc đã quyết toán.

Khi kết nối trở lại:

1. Đối chiếu mã giao dịch và phiên bản chỉ dẫn đã sử dụng.
2. Không cộng lại giao dịch đã tiếp nhận trước đó.
3. Nếu chỉ dẫn đã thay đổi trong lúc thiết bị ngoại tuyến, giữ dấu vết cả hai phiên bản và đưa chênh lệch ra tra soát.
4. Tách việc nhận bản ghi về tiền thực nhận khỏi việc chấp nhận hoàn tất nghĩa vụ thu.
5. Không tự sửa số tiền thực nhận thành số mới nhất của máy chủ.

Ví dụ, người bán đã giảm tiền hàng trong khi thiết bị chưa nhận thay đổi. Nếu nhân viên thực thu theo chỉ dẫn cũ, cần xác minh và xử lý khoản thu dư hoặc hiệu lực của thay đổi theo quy trình. Không xóa dấu vết khoản chênh lệch.

### 5.3. Cập nhật sai thứ tự

Thông điệp “đã thu tiền” có thể đến trung tâm trước thông điệp “giao thành công”, hoặc xác nhận thanh toán điện tử đến sau kết quả giao hàng. Thứ tự nhận thông điệp không nhất thiết là thứ tự nghiệp vụ.

BA cần yêu cầu lưu cả thời điểm sự kiện và thời điểm hệ thống nhận, liên kết về cùng lần giao, rồi áp dụng điều kiện chuyển trạng thái. Một bản ghi tiền đến sớm có thể chờ ghép bằng chứng giao tương ứng. Không suy diễn rằng tiền chưa từng thu chỉ vì trạng thái giao hiện tại chưa kịp đổi, cũng không cho phép một bản quét kho cũ làm lùi kết quả thu đã được xác nhận.

Nếu bằng chứng cho thấy giao thất bại nhưng có giao dịch thu tiền, đó là ngoại lệ cần xác minh. Có thể có đặt cọc được phép, hoàn tiền chưa ghi nhận hoặc gán nhầm giao dịch; không tự chọn một nguyên nhân để đóng vụ việc.

### 5.4. Giao hàng, thu tiền và chuyển trả là ba luồng trạng thái

| Luồng | Một số trạng thái có thể dùng | Điều kiện nghiệp vụ cần kiểm tra |
|---|---|---|
| Giao hàng | Chờ giao, giao một phần, giao đủ, không giao, hoàn | Kiện và số lượng thực giao, bằng chứng giao, người có thẩm quyền chấp nhận |
| Thu tiền | Chưa thu, chờ xác nhận, thu một phần, thu đủ, thu thừa, đang tra soát | Chỉ dẫn hợp lệ, giao dịch thực thu, cấu thành khoản, số còn lại |
| Bàn giao và quyết toán | Chưa nộp, đã nộp một phần, đã nộp đủ, chờ đối soát, đã chuyển trả | Bảng kê được hai bên xác nhận, tiền vào đúng kênh, khoản khấu trừ và giao dịch chuyển trả |

Tên trạng thái có thể khác giữa doanh nghiệp. Điều không được bỏ là ý nghĩa độc lập của chúng. Có bằng chứng giao hàng không đủ kết luận đã nộp tiền; chuyển tiền cho người bán cũng không phải bằng chứng mọi kiện đều đã giao.

## 6. Dùng bằng chứng để truy được trách nhiệm

### 6.1. Ba nguồn bằng chứng bổ trợ nhau

**Nhật ký quét mã** cho biết kiện được ghi nhận tại đâu, vào sự kiện nào và do ai thao tác. Nó hỗ trợ xác định chuỗi bàn giao hàng, nhưng một lần quét không chứng minh rằng người nhận đã trả đúng tiền.

**Bằng chứng giao hàng** gắn với lần giao, kiện và phần hàng được chấp nhận. Theo quy trình có thể gồm xác nhận của người nhận, số lượng giao thực tế, ghi chú tình trạng và tham chiếu liên quan. Trường tiền nếu có phải nêu rõ là “phải thu” hay “đã thực thu”, không để một số không nhãn.

**Bảng kê thu hộ** tập hợp giao dịch tiền để bàn giao và đối soát. Bảng kê cần tách tiền hàng, phí vận chuyển và từng loại thu thêm, đồng thời tách phương thức thanh toán. Tổng tiền mặt phải nộp không được bằng tổng mọi phương thức một cách máy móc.

Không yêu cầu tạo hoặc sửa bằng chứng để hợp thức hóa chênh lệch. Khi thiếu bằng chứng, giữ trạng thái đang xác minh và thực hiện luồng bổ sung hợp lệ. Thông tin chứng minh giao hàng và thanh toán chỉ nên hiển thị cho vai trò cần xử lý nghiệp vụ.

### 6.2. Bảng kê nên kiểm tra được gì?

Một dòng bảng kê có thể đại diện cho một giao dịch thu hoặc một nghĩa vụ được phân bổ, nhưng phải biết rõ cấp dữ liệu đó. Không cộng tổng đơn hàng lại trên mỗi dòng giao dịch thành phần.

Các cột nghiệp vụ quan trọng gồm:

- Mã bảng kê, kỳ đối soát, đơn vị tiền và phạm vi nhân viên hoặc bưu cục.
- Mã đơn, vận đơn, kiện, lần giao và mã giao dịch thu liên quan.
- Tiền hàng thực thu, phí vận chuyển thực thu và khoản thu thêm thực thu theo loại.
- Tiền mặt, thanh toán điện tử đã xác nhận và khoản đang chờ riêng biệt.
- Số đã nộp, số còn phải nộp, số thừa hoặc thiếu và trạng thái xác nhận bàn giao.
- Bên được hưởng, khoản khấu trừ được duyệt, số cần chuyển trả và giao dịch chuyển trả.
- Ngoại lệ, người chịu trách nhiệm xử lý, lý do điều chỉnh và tham chiếu bằng chứng.

Nếu tiền đi qua nhân viên, bưu cục rồi bộ phận tài chính, mỗi lần chuyển trách nhiệm giữ tiền cần có số giao và số nhận được xác nhận. Chỉ việc bấm “đã nộp” một phía chưa đủ kết thúc trách nhiệm của bên giao nếu quy trình yêu cầu bên nhận xác nhận.

### 6.3. Ma trận ngoại lệ phục vụ phân tích

| Hiện tượng | Không được kết luận vội | Điểm cần đối chiếu |
|---|---|---|
| Tổng thu đúng nhưng tiền hàng thấp, phụ phí cao | “Không lệch tổng nên đúng” | Phiên bản chỉ dẫn, quyền hưởng từng khoản, phê duyệt phụ phí |
| Người nhận phản ánh bị thu hai lần phí | “Hai kiện thì hai phí” | Cấp tính phí, mã khoản phải thu, lịch sử đã thu và phần còn lại |
| Bảng kê thiếu tiền mặt | “Có chuyển khoản nên đã đủ” | Tách kênh tiền, số mặt thực nhận, các lần nộp và hoàn đã duyệt |
| Hàng đã hoàn nhưng còn khoản phải thu | “Nhân viên chắc chắn chưa nộp” | Khoản nào chưa thu, khoản nào từng thu, điều kiện hủy hoặc hoàn tiền |
| Tiền điện tử vào nhưng chưa có kết quả giao | “Cứ đánh dấu giao thành công” | Giao dịch gán đúng lần giao không, thông điệp giao đến muộn hay giao thất bại |
| Có thu thêm nhưng không có căn cứ | “Gộp vào vận chuyển cho khớp” | Nguồn phát sinh, quyền duyệt, phạm vi thu; đưa chờ xử lý nếu chưa đủ |

## 7. Chuyển thành quy tắc và tiêu chí nghiệm thu

### 7.1. Các quy tắc cần chốt với vận hành

1. Mỗi nguồn chỉ dẫn có định nghĩa rõ “tiền COD” và cấu thành tổng thu; không dùng một trường cho nhiều ý nghĩa mà không có phiên bản.
2. Mỗi khoản phải có mã, loại, người trả, người hưởng, phạm vi áp dụng và căn cứ. Thiếu căn cứ phê duyệt của khoản thu thêm thì không đưa khoản đó vào chỉ dẫn thu tại cửa.
3. Khi chia kiện hoặc giao một phần, tổng tiền hàng được phân bổ, đã thu và bị hủy phải truy ngược được về nghĩa vụ của đơn; không làm tăng tiền do sao chép dữ liệu.
4. Một khoản phí chỉ thu một lần phải dùng chung định danh nghĩa vụ qua các kiện và lần giao. Nếu giao song song, việc ghi nhận sử dụng nghĩa vụ này phải ngăn hai người cùng thu.
5. Kết quả thu phải tách số phải thu, số thực nhận, phương thức và phần đã phân bổ. Không sửa số thực nhận chỉ để bằng số phải thu.
6. Chuyển trạng thái thu cần giao dịch và bằng chứng theo quy trình, không chỉ dựa vào quét mã hoặc trạng thái giao thành công.
7. Điều chỉnh sau thu phải có dấu vết và tham chiếu khoản gốc; không ghi đè mất lịch sử hoặc ghi nhận đã hoàn khi tiền chưa hoàn.
8. Bảng kê phải tách tiền giữ hộ với khoản nhà vận chuyển hưởng, tiền mặt với điện tử, thu với nộp và chuyển trả.
9. Mỗi ngoại lệ có người chịu trách nhiệm, hạn xử lý theo thỏa thuận vận hành và điều kiện đóng. Không tự chuyển khoản thiếu thành chiết khấu hoặc khoản thu thêm.

Các quy tắc này cần được cụ thể hóa bằng thỏa thuận của doanh nghiệp: có cho giao khi thu thiếu không, ai được đổi tiền hàng, thời điểm khóa bảng kê và cách thu phí khi hoàn. Bài học không tự đặt câu trả lời thay cho hợp đồng.

### 7.2. Tiêu chí nghiệm thu minh họa

| Mã | Điều kiện và sự kiện | Kết quả cần quan sát |
|---|---|---|
| NT-01 | Tiền hàng 500.000 đồng; phí 30.000 đồng do người bán chịu, chưa khấu trừ; người nhận chưa trả trước | Chỉ dẫn thu người nhận là 500.000 đồng; phí 30.000 đồng nằm ở nghĩa vụ của người bán, không cộng vào thu tại cửa |
| NT-02 | Phí 30.000 đồng do người nhận chịu nhưng kênh thanh toán xác nhận đã trả trước khoản phí | Không thu lại 30.000 đồng; vẫn giữ bằng chứng phí đã thanh toán và người hưởng |
| NT-03 | Thực hiện `LG-1` trong ví dụ `DH-401`, giao `K-A` và thu đủ | Ghi tiền hàng 700.000, vận chuyển 60.000, đóng gói 20.000; tổng 780.000 đồng; `K-B` còn tiền hàng 500.000 đồng |
| NT-04 | Sau NT-03, giao `K-B` | Chỉ dẫn thu 500.000 đồng; không phát sinh lại phí 60.000 hoặc khoản đóng gói 20.000 đồng |
| NT-05 | Gửi lại cùng mã giao dịch thu 780.000 đồng do đồng bộ thử lại | Không tăng tổng thu; trả kết quả giao dịch đã tiếp nhận và giữ nhật ký lần thử lại |
| NT-06 | Một giao dịch khác mã tiếp tục khai đã thu phí vận chuyển chung vốn đã tất toán | Không phân bổ thêm vào cùng nghĩa vụ; cảnh báo thu trùng và xử lý tiền thực tế nếu có bằng chứng, không âm thầm bỏ giao dịch |
| NT-07 | Nhân viên nhập khoản thu thêm 15.000 đồng nhưng không có phê duyệt theo quy trình | Khoản đó không được cộng vào chỉ dẫn thu hợp lệ; nêu rõ thiếu căn cứ và người cần xử lý |
| NT-08 | Thực thu đủ 530.000 đồng nhưng phân loại 480.000 tiền hàng và 50.000 phí; chỉ dẫn là 500.000 và 30.000 | Phát hiện sai cấu thành dù tổng bằng nhau; chưa cho quyết toán theo phân loại sai |
| NT-09 | Thiết bị gửi bản thu ngoại tuyến theo chỉ dẫn cũ, trong khi chỉ dẫn trung tâm đã thay đổi | Lưu số thực nhận và phiên bản cũ; so sánh chênh lệch, đưa chờ tra soát, không tự viết lại lịch sử |
| NT-10 | Bằng chứng giao đến sau bản thu của cùng lần giao | Có thể ghép đúng sự kiện khi đủ điều kiện; không tạo bản thu mới hoặc tự đánh dấu giao thành công chỉ từ bản thu |
| NT-11 | Tổng thu xác nhận 1.280.000 đồng gồm tiền mặt 800.000 và điện tử 480.000; xác nhận nộp tiền mặt 790.000 | Hiện thiếu nộp 10.000 đồng tiền mặt; không yêu cầu nộp lại phần điện tử, không đóng lệch bằng cách cộng chéo kênh |
| NT-12 | `K-B` được hoàn trong nhánh chỉ giao `K-A`, không có tiền hàng từng thu cho `K-B` | Hủy nghĩa vụ thu 500.000 đồng theo chỉ dẫn hoàn hợp lệ; không sinh giao dịch hoàn tiền giả cho khoản chưa từng thu |

Không chỉ kiểm thử tổng cuối. Phải đối chiếu cả cấu thành, phần còn phải thu, quyền hưởng, trách nhiệm giữ tiền và số tiền được chuyển trả.

## Lỗi thường gặp và cách sửa

| Biểu hiện hoặc cách làm sai | Nguyên nhân và hệ quả thực tế | Cách sửa cụ thể |
|---|---|---|
| Ghi tổng người nhận trả vào một ô “COD”, không ghi cấu thành | Tên trường giữa các bên khác nghĩa; không xác định được ai hưởng phí và ai nhận tiền hàng | Chốt định nghĩa trường trong hợp đồng dữ liệu. Sai: COD 530.000 không nhãn → Đúng: hàng 500.000, vận chuyển 30.000, thu thêm 0; tổng tại cửa 530.000 đồng |
| Người bán chịu phí nhưng vẫn cộng phí vào chỉ dẫn tại cửa | Nhầm người chịu phí với người thực hiện thu; người nhận trả khoản không có nghĩa vụ | Tách người trả và cách quyết toán. Sai: hàng 500.000 + phí người bán 30.000 = thu khách 530.000 → Đúng: thu khách 500.000, ghi nghĩa vụ phí của người bán riêng |
| Mỗi kiện hoặc mỗi lần giao lại đều có toàn bộ phí vận đơn | Sao chép chỉ dẫn tổng mà không giữ mã nghĩa vụ; giao nhiều kiện gây thu phí nhiều lần | Dùng một mã phí chung, phần còn phải thu và cơ chế xác nhận quyền thu khi giao song song. Chỉ một lần thu được phân bổ vào cùng nghĩa vụ phí 60.000 đồng trong ví dụ DH-401 |
| Thấy quét “giao thành công” thì ghi đã thu và đã nộp đủ | Gộp trạng thái hàng, thu tiền và bàn giao; trách nhiệm giữ tiền biến mất trước khi có xác nhận | Quét chỉ hỗ trợ hàng; giao dịch thu có số thực nhận và kênh; số nộp cần bên nhận tiền xác nhận. Giữ ba luồng trạng thái độc lập |
| Tổng thu đúng nên bỏ qua tiền hàng bị chuyển thành phụ phí | Kiểm tra mỗi tổng cuối; tiền của người bán bị phân chia sai cho nhà vận chuyển | Đối chiếu từng mã khoản với chỉ dẫn. Sai: hàng 480.000, phí 50.000 thay cho 500.000 và 30.000 → Đúng: giữ tổng 530.000 nhưng chặn quyết toán sai cấu thành, sửa phân loại có dấu vết |
| Lấy tiền điện tử cộng vào tiền mặt đã nộp để đóng thiếu quỹ | Không tách kênh thu; số đã vào tài khoản bị tính hai lần, thiếu nộp vẫn tồn tại | So riêng nghĩa vụ tiền mặt và từng biên nhận. Phải nộp 800.000, đã nhận 790.000 → còn thiếu nộp 10.000 đồng dù điện tử 480.000 đã xác nhận |
| Đồng bộ ngoại tuyến bằng cách thay tiền thực nhận theo chỉ dẫn mới | Nhầm số phải thu với số đã nhận; mất bằng chứng khoản dư và không thể hoàn đúng | Giữ số thực nhận, phiên bản cũ, bản có hiệu lực và chênh lệch; mở tra soát, chỉ lập hoàn khi có căn cứ và bằng chứng chi thực tế |

## Bài thực hành

Các bài dưới đây là **bốn tình huống độc lập**, không cộng dồn số liệu. Số tiền dùng đồng Việt Nam; không có khoản nào khác ngoài dữ kiện đã nêu. Đầu ra cần tách hàng hóa, nghĩa vụ thu, dòng tiền và quyền hưởng.

### Bài 1. Phân loại và tính tiền sau hai lần giao

Một vận đơn có hai kiện. Kiện `P` có tiền hàng 300.000 đồng, kiện `Q` có tiền hàng 450.000 đồng. Được phép giao riêng từng kiện. Các thỏa thuận của riêng tình huống này:

- Người bán chịu phí vận chuyển 40.000 đồng, được khấu trừ từ tiền hàng đã thu khi quyết toán.
- Người nhận chịu khoản đóng gói bổ sung 10.000 đồng cho kiện `P`, đã phê duyệt; khoản này thuộc nhà vận chuyển.
- Không có phí dịch vụ thu hộ, trả trước, khoản thu thêm khác hoặc hoàn tiền.
- Giao thành công `P` trước, sau đó giao thành công `Q`.
- Toàn bộ số phải thu được xác nhận đã thu đủ, gồm 500.000 đồng tiền mặt và 260.000 đồng điện tử vào tài khoản thu được chỉ định.
- Nhân viên đã bàn giao và được xác nhận nhận đủ 500.000 đồng tiền mặt.

**Đầu ra:** Lập bảng số phải thu từng lần giao, tổng tiền hàng giữ hộ, tổng người nhận trả, số người bán được chuyển, số nhà vận chuyển được hưởng và chênh lệch tiền mặt. Nếu thông điệp thu của kiện `P` được gửi lại cùng mã, chỉ rõ các số nào được phép thay đổi và vì sao.

### Bài 2. Giao một phần, sự kiện trùng và sai thứ tự

Vận đơn `VD-502` có `K-X` tiền hàng 400.000 đồng và `K-Y` tiền hàng 200.000 đồng. Được phép giao riêng. Phí vận chuyển 30.000 đồng do người nhận chịu, chỉ thu một lần tại lần giao thành công đầu tiên; nhà vận chuyển hưởng. Không trả trước, không thu thêm và không có khoản khấu trừ.

Lần giao `LG-X1` thất bại, chưa giao hàng và chưa nhận tiền. Lần `LG-Y1` sau đó giao thành công `K-Y`, có bằng chứng giao và thu 230.000 đồng tiền mặt theo giao dịch `TX-Y`. Trung tâm nhận bản tin `TX-Y` hai lần cùng mã, một bản quét giao thành công trùng và cuối cùng mới nhận thông điệp thất bại cũ của `LG-X1`. `K-X` vẫn chờ giao lại; chưa có bàn giao tiền mặt.

**Đầu ra:** Lập bảng số đã thu và còn phải thu của hai khoản tiền hàng cùng khoản phí chung; xác định số tiền mặt nhân viên còn giữ. Nêu trạng thái hàng theo kiện và viết ba tiêu chí Given–When–Then cho gửi lại giao dịch, bản quét trùng và thông điệp thất bại đến muộn.

### Bài 3. Thu ngoại tuyến theo chỉ dẫn hết hiệu lực

Vận đơn `VD-503` có một kiện `K-M`. Chỉ dẫn `v1` trên thiết bị ghi tiền hàng 600.000 đồng. Người bán phê duyệt `v2` giảm còn 550.000 đồng; quy tắc của tình huống này xác định `v2` đã có hiệu lực trước lúc thực thu. Phí vận chuyển 40.000 đồng do người bán thanh toán riêng theo kỳ, không khấu trừ từ tiền hàng và không thu tại cửa. Không có khoản thu thêm.

Thiết bị ngoại tuyến chưa nhận `v2`. Nhân viên giao đủ kiện và thực nhận 600.000 đồng tiền mặt, có biên nhận và bản ghi `TX-M` tham chiếu `v1`. Khi kết nối lại, trung tâm nhận `TX-M` trước; bằng chứng giao đủ cùng lần giao đến sau. Số tiền được giữ nguyên, chưa nộp, chưa hoàn và chưa chuyển trả. Phần vượt chỉ dẫn có hiệu lực phải chờ xác minh để hoàn, không được coi là phụ phí.

**Đầu ra:** Xác định số phải thu hợp lệ, thực thu, phần được phân bổ và phần dư. Liệt kê ít nhất năm thông tin cần giữ để tra soát. Mô tả trạng thái trước/sau khi bằng chứng giao đến, rồi viết bốn tiêu chí nghiệm thu cho giữ số thực nhận, đối chiếu phiên bản, ghép bằng chứng đến muộn và đóng hoàn tiền.

### Bài 4. Thiết kế bảng kê và điều kiện đóng đối soát

Vận đơn `VD-504` có `K-U` hàng 200.000 đồng, `K-V` hàng 300.000 đồng và `K-W` hàng 500.000 đồng. Được giao riêng. Phí vận chuyển 40.000 đồng do người nhận chịu, thu một lần khi giao thành công đầu tiên, nhà vận chuyển hưởng. Đóng gói 20.000 đồng cho `K-V` đã được duyệt nhưng chỉ được thu nếu giao thành công kiện này; khi hoàn mà chưa giao thì hủy nghĩa vụ khoản đóng gói đó. Phí dịch vụ thu hộ cố định 10.000 đồng do người bán chịu, khấu trừ một lần nếu có ít nhất một kiện giao thành công.

`K-U` giao thành công trước, tiếp đó `K-W` giao thành công; mỗi kiện có bằng chứng và giao dịch riêng. `K-V` chưa từng giao, chưa thu tiền hàng hoặc đóng gói, đã hoàn theo chỉ dẫn hợp lệ. Tổng thực thu đủ theo nghĩa vụ còn hiệu lực, gồm 440.000 đồng tiền mặt và 300.000 đồng điện tử đã xác nhận. Bên nhận quỹ chỉ xác nhận 430.000 đồng tiền mặt; chưa chuyển trả người bán. Không có trả trước, hoàn tiền thực tế hoặc phí hoàn. Chính sách không cho tự giảm quyền hưởng người bán để bù thiếu nộp; chỉ ghi “đã chuyển trả” khi có giao dịch chuyển tiền xác nhận.

**Đầu ra:** Thiết kế bảng kê tổng hợp có các cột phải thu, thực thu, còn thiếu/thừa, người hưởng và bằng chứng, đồng thời phân biệt khoản hủy vì chưa thu với hoàn tiền. Tính số người bán có quyền nhận, nhà vận chuyển hưởng và thiếu nộp tiền mặt. Viết sáu quy tắc vận hành và bốn tiêu chí Given–When–Then bao phủ giao một phần, hủy khoản chưa thu, thiếu nộp và chuyển trả.

## Câu hỏi tự kiểm tra

1. Vì sao không thể ánh xạ hai trường cùng tên `cod_amount` nếu chưa xác nhận định nghĩa của từng bên?
2. Phí vận chuyển do người bán chịu và khấu trừ cuối kỳ khác gì khoản người nhận trả tại cửa?
3. Một lần quét mã kiện và một giao dịch thu chứng minh những sự kiện khác nhau nào?
4. Tại sao tổng thực thu bằng tổng phải thu vẫn chưa đủ để kết luận có thể quyết toán?
5. “Đã thu đủ”, “đã nộp đủ” và “đã chuyển trả” có thể dùng thay nhau không? Mỗi trạng thái cần loại bằng chứng nào?
6. Nếu kiện hoàn chưa từng được thu tiền hàng, vì sao ghi một giao dịch hoàn tiền hàng sẽ làm sai sổ?
7. Vì sao ảnh chuyển khoản do người nhận gửi chưa đủ để tự động đóng nghĩa vụ thu và cho mọi người xem bằng chứng thanh toán?

## Đáp án gợi ý

<details>
<summary>Đáp án Bài thực hành: Bài 1–4</summary>

### Bài 1. Phân loại và tính tiền sau hai lần giao

| Chỉ tiêu | Kết quả và lý do |
|---|---|
| Lần giao `P` | 300.000 tiền hàng + 10.000 đóng gói = **310.000 đồng**; không cộng phí 40.000 do người bán chịu |
| Lần giao `Q` | **450.000 đồng** tiền hàng; không lặp khoản đóng gói của `P` |
| Tiền hàng thực thu giữ hộ | **750.000 đồng**, bằng 300.000 + 450.000 |
| Tổng người nhận trả | **760.000 đồng**, gồm tiền hàng và 10.000 đồng đóng gói |
| Số người bán được chuyển | 750.000 − 40.000 = **710.000 đồng**, vì chỉ khấu trừ khoản phí đã thỏa thuận |
| Nhà vận chuyển hưởng | 40.000 vận chuyển + 10.000 đóng gói = **50.000 đồng** |
| Kiểm tra phân chia | 710.000 + 50.000 = **760.000 đồng**; phí khấu trừ không tăng tổng thu tại cửa |
| Bàn giao tiền mặt | Phải nộp 500.000, đã được xác nhận 500.000: **chênh lệch bằng 0**; 260.000 điện tử không phải tiền mặt nhân viên cần nộp |

Gửi lại cùng mã giao dịch không thay đổi số đã thu, còn phải thu, phải nộp hoặc chuyển trả; chỉ có thể bổ sung dấu vết tiếp nhận lại. Đây là cùng sự kiện được gửi lại, không phải một lần nhận tiền mới. Các số 710.000 và 50.000 thể hiện quyền hưởng, chưa tự chứng minh đã chuyển tiền.

### Bài 2. Giao một phần, sự kiện trùng và sai thứ tự

| Nghĩa vụ | Phải thu ban đầu | Đã thu hợp lệ | Còn phải thu |
|---|---:|---:|---:|
| Hàng `K-X` | 400.000 | 0 | 400.000 |
| Hàng `K-Y` | 200.000 | 200.000 | 0 |
| Phí chung `VD-502` | 30.000 | 30.000 | 0 |

Nhân viên giữ **230.000 đồng tiền mặt**, chưa bàn giao. `K-Y` đã giao, `K-X` chờ giao lại và vận đơn mới giao một phần; lần thất bại không tất toán khoản phí, còn lần thành công `LG-Y1` đã thu phí một lần.

- **Given** `TX-Y` đã được tiếp nhận, **When** nhận lại cùng mã và cùng nội dung, **Then** tổng thu vẫn 230.000 đồng và tiền mặt còn giữ vẫn 230.000 đồng, có nhật ký gửi lại. Không có tiền mới để cộng.
- **Given** bằng chứng `LG-Y1` đã xác nhận và khoản thu đã ghi, **When** quét giao thành công của cùng kiện bị gửi trùng, **Then** không tạo giao dịch thu mới, nghĩa vụ phí vẫn còn 0. Quét chỉ phản ánh hàng.
- **Given** `LG-Y1` thành công nhưng `LG-X1` thất bại, **When** bản tin thất bại của `LG-X1` đến muộn, **Then** chỉ ghép vào `LG-X1`, không lùi `K-Y` hoặc xóa thu phí. Hai lần giao có định danh và phạm vi khác nhau.

### Bài 3. Thu ngoại tuyến theo chỉ dẫn hết hiệu lực

Phải thu hợp lệ là **550.000 đồng** theo `v2`. Thực thu là **600.000 đồng tiền mặt**; khi đủ căn cứ xác minh, phân bổ 550.000 đồng vào nghĩa vụ tiền hàng, phần dư **50.000 đồng** chờ xử lý hoàn. Không còn thiếu tiền hàng nhưng ngoại lệ tiền thừa chưa đóng. Nhân viên còn chịu trách nhiệm với toàn bộ 600.000 đồng đang giữ, không chỉ 550.000 đồng; phí 40.000 của người bán nằm ở thanh toán riêng.

Thông tin cần giữ gồm: mã vận đơn/kiện/lần giao; mã `TX-M`; 600.000 đồng và phương thức tiền mặt; người thực hiện; thời điểm thực thu và thời điểm trung tâm nhận; chỉ dẫn `v1` đã dùng; `v2` với phê duyệt và thời điểm hiệu lực; tham chiếu biên nhận, bằng chứng giao; người xử lý ngoại lệ và giao dịch hoàn liên kết nếu về sau có. Chỉ cấp quyền xem bằng chứng theo vai trò, không cần phát tán thông tin người nhận cho người không liên quan.

Trước khi bằng chứng giao đến: có bản ghi tiền thực nhận 600.000 đồng chờ đối chiếu, chênh lệch dự kiến 50.000 đồng, chưa tự xác nhận giao đủ từ bản thu. Khi bằng chứng giao đúng lần đến: xác nhận phần giao đủ, chấp nhận phân bổ 550.000 đồng khi đủ điều kiện; phần dư 50.000 đồng vẫn chờ hoàn, chưa nộp và chưa chuyển trả theo dữ kiện.

1. **Given** bản ghi `TX-M` chứng minh nhận 600.000 tiền mặt, **When** đồng bộ về trung tâm, **Then** giữ nguyên 600.000 và tham chiếu `v1`, không đổi thực thu thành 550.000. Sửa số sẽ làm mất dấu tiền dư.
2. **Given** `v2` hợp lệ trước lúc thu, **When** đối chiếu chỉ dẫn và biên nhận, **Then** phải thu là 550.000, phần dư 50.000 mở ngoại lệ có người xử lý, không gán thành phụ phí. Khoản phí không phát sinh chỉ vì thu dư.
3. **Given** giao dịch đã lưu trước bằng chứng giao, **When** bằng chứng cùng lần giao đến muộn và được xác minh, **Then** ghép vào giao dịch đã có, không thu hoặc ghi giao dịch lần hai. Thứ tự nhận không tạo thêm dòng tiền.
4. **Given** 50.000 đang chờ hoàn, **When** mới có yêu cầu hoặc phê duyệt hoàn mà chưa có xác nhận chi, **Then** chưa ghi đã hoàn. Chỉ đóng khi giao dịch hoàn đúng người nhận, đúng số và có bằng chứng theo quy trình; dữ kiện hiện tại chưa đạt điều kiện đó.

### Bài 4. Thiết kế bảng kê và điều kiện đóng đối soát

Bảng kê dưới đây là mẫu tổng hợp theo **loại nghĩa vụ**, không cộng cột bàn giao tiền với cột quyền hưởng để tránh tính hai lần. “Phải thu” là nghĩa vụ còn hiệu lực tại cửa sau xử lý hoàn; số khấu trừ và bàn giao được tách ở bảng tiếp theo.

| Khoản | Phải thu người nhận | Thực thu | Thiếu/thừa tại cửa | Người hưởng | Tham chiếu cần có |
|---|---:|---:|---:|---|---|
| Hàng `K-U` | 200.000 | 200.000 | 0 | Người bán | Chỉ dẫn, bằng chứng giao U, giao dịch thu U |
| Hàng `K-W` | 500.000 | 500.000 | 0 | Người bán | Chỉ dẫn, bằng chứng giao W, giao dịch thu W |
| Hàng `K-V` | 0 sau hủy | 0 | 0 | Không có tiền đã thu để phân chia | Nghĩa vụ gốc 300.000 và chỉ dẫn hoàn/hủy hợp lệ |
| Vận chuyển chung | 40.000 | 40.000 | 0 | Nhà vận chuyển | Mã nghĩa vụ chung, phân bổ ở lần giao U |
| Đóng gói `K-V` | 0 sau hủy | 0 | 0 | Không phát sinh quyền hưởng khoản này trong nhánh hoàn | Nghĩa vụ gốc 20.000, điều kiện chỉ thu khi giao thành công |
| **Tổng tại cửa** | **740.000** | **740.000** | **0** | Phân chia theo từng khoản | Bảng kê liên kết giao dịch không lặp |

| Kiểm soát bổ sung | Giá trị và cách đọc |
|---|---|
| Tiền hàng thuộc người bán trước khấu trừ | 200.000 + 500.000 = **700.000 đồng** |
| Phí thu hộ khấu trừ | **10.000 đồng**, một lần; không cộng vào tổng tại cửa |
| Quyền nhận ròng của người bán | 700.000 − 10.000 = **690.000 đồng**; chưa chuyển trả |
| Nhà vận chuyển hưởng | 40.000 vận chuyển + 10.000 thu hộ = **50.000 đồng** |
| Kiểm tra quyền hưởng | 690.000 + 50.000 = **740.000 đồng** |
| Tiền mặt phải nộp / bên nhận xác nhận | 440.000 / 430.000 đồng, theo biên nhận quỹ |
| Thiếu nộp tiền mặt | **10.000 đồng**; điện tử 300.000 đã xác nhận không bù chéo khoản này |
| Tiền chuyển trả người bán đã xác nhận | **0 đồng**; tính quyền nhận không đồng nghĩa đã chuyển |

Không tạo giao dịch hoàn tiền 320.000 đồng cho hàng và đóng gói `K-V`: chưa từng nhận số tiền đó. Hủy nghĩa vụ có dấu vết chứ không tạo một dòng tiền chi giả. Sau bàn giao, quỹ xác nhận mới nhận 430.000 đồng tiền mặt; thiếu nộp 10.000 đồng vẫn truy theo người đang chịu trách nhiệm, không tự giảm quyền nhận ròng 690.000 đồng của người bán.

Sáu quy tắc vận hành đề xuất:

1. Tiền hàng phân bổ theo kiện thực giao, tổng đã thu chỉ 700.000 đồng; khoản 300.000 đồng chưa thu của `K-V` được hủy theo chỉ dẫn hoàn.
2. Phí vận chuyển chung dùng một mã nghĩa vụ, thu 40.000 ở lần giao U; lần giao W không thu lại.
3. Đóng gói `K-V` chỉ có quyền thu khi giao thành công; nhánh hoàn hủy khoản 20.000 chưa thu, không hoàn tiền giả.
4. Phí thu hộ 10.000 do người bán chịu được khấu trừ một lần vì có kiện giao thành công; người nhận không phải trả khoản đó.
5. Bảng kê tách 440.000 tiền mặt và 300.000 điện tử; biên nhận 430.000 chỉ giải phóng trách nhiệm giữ tiền mặt trong phạm vi đã nhận. Thiếu 10.000 cần người xử lý và căn cứ đóng, không tự biến thành giảm giá hay phí.
6. Quyền nhận ròng người bán là 690.000; chỉ ghi đã chuyển khi có giao dịch đúng người hưởng và số tiền được xác nhận. Thiếu nộp là ngoại lệ riêng, không tự làm giảm quyền hưởng và không đóng toàn bộ bảng kê khi chưa giải quyết.

Bốn tiêu chí Given–When–Then:

- **Given** U và W giao thành công, V hoàn, **When** lập bảng kê, **Then** tiền hàng thực thu 700.000 và vận đơn thể hiện kết quả giao một phần kèm phần hoàn, không đánh dấu mọi kiện đã giao. Bằng chứng theo từng kiện quyết định phạm vi tiền hàng.
- **Given** V chưa từng thu, **When** chấp nhận chỉ dẫn hoàn và hủy nghĩa vụ, **Then** hàng 300.000 và đóng gói 20.000 không còn phải thu nhưng không có giao dịch hoàn tiền. Hủy khoản phải thu khác chi tiền hoàn.
- **Given** 440.000 tiền mặt đã thu và quỹ chỉ nhận 430.000, **When** đối soát, **Then** mở thiếu nộp 10.000 với người chịu trách nhiệm, không lấy 300.000 điện tử cộng bù hoặc trừ quyền người bán. Chênh lệch phải được giải quyết ở đúng kênh.
- **Given** đã tính quyền nhận 690.000 nhưng chưa có giao dịch chuyển tiền, **When** người dùng yêu cầu đóng trạng thái chuyển trả, **Then** không ghi “đã chuyển trả”, nêu thiếu bằng chứng xác nhận. Chỉ khi có giao dịch hợp lệ mới chuyển trạng thái tương ứng; thiếu nộp còn mở vẫn phải được theo dõi riêng.

</details>

<details>
<summary>Đáp án Câu hỏi tự kiểm tra: Câu 1–7</summary>

1. Một bên có thể dùng `cod_amount` chỉ cho tiền hàng, bên khác dùng cho cả hàng và phí. Ánh xạ theo tên sẽ làm thu thừa/thiếu hoặc phân chia sai; cần đối chiếu cấu thành, người trả, loại tiền và trạng thái trả trước.
2. Khấu trừ cuối kỳ lấy từ quyền nhận tiền của người bán theo thỏa thuận, không tăng số người nhận phải trả. Thu tại cửa là nghĩa vụ của người nhận ở lần giao cụ thể; lẫn hai cách này có thể thu hai lần cùng phí.
3. Quét mã chứng minh một thao tác ghi nhận kiện trong luồng hàng theo nhật ký, không chứng minh tiền đã nhận. Giao dịch thu chứng minh số tiền, phương thức và người thu theo bằng chứng chấp nhận được; hai loại cần liên kết chứ không thay thế nhau.
4. Các thành phần có thể bị phân loại sai hoặc gán nhầm người hưởng dù tổng bằng nhau; cũng có thể chưa nộp tiền, chưa đủ bằng chứng hoặc còn giao dịch trùng. Quyết toán cần đúng cấu thành, quyền hưởng, kênh tiền và trạng thái bàn giao.
5. Không. “Đã thu đủ” cần giao dịch thực thu được xác nhận và phân bổ đủ vào nghĩa vụ; “đã nộp đủ” cần chứng từ bàn giao/tiền vào kênh và xác nhận bên nhận theo quy trình; “đã chuyển trả” cần giao dịch chuyển đúng bên hưởng được xác nhận. Các mốc giải phóng trách nhiệm khác nhau.
6. Khoản chưa thu chỉ là nghĩa vụ phải hủy hoặc điều chỉnh theo kết quả hoàn hợp lệ. Ghi đã hoàn sẽ tạo tiền chi không có tiền thu gốc, làm sai số dư, dòng tiền và trách nhiệm người giữ tiền.
7. Ảnh có thể không chứng minh giao dịch đã được kênh chấp nhận, vào đúng tài khoản hoặc gán đúng nghĩa vụ; cần đối chiếu xác nhận của kênh thanh toán. Bằng chứng còn chứa dữ liệu cá nhân nên chỉ người có nhiệm vụ được xem phần cần thiết, không mở quyền rộng chỉ để tiện đối soát.

</details>

## Checklist nghiệm thu

- [ ] Định nghĩa trường “COD” của từng nguồn ghi rõ có/không gồm phí; một mẫu dữ liệu đối chiếu cho ra cùng cấu thành sau ánh xạ.
- [ ] Mỗi khoản có mã nghĩa vụ, loại tiền, người trả, người hưởng, phạm vi đơn/kiện/vận đơn/lần giao và căn cứ phiên bản hiệu lực.
- [ ] Phí người bán chịu hoặc đã trả trước không xuất hiện lại trong tổng người nhận phải trả của lần giao thử nghiệm.
- [ ] Giao một phần chỉ thu phần hàng được phép giao; tổng phân bổ, đã thu, hủy và còn phải thu khớp với nghĩa vụ gốc cùng các điều chỉnh được duyệt.
- [ ] Phí thu một lần không tăng khi quét lại, giao lại, gửi lại cùng mã hoặc khi hai kiện giao song song; trường hợp không xác định được quyền thu có nhánh ngoại lệ.
- [ ] Số phải thu và số thực nhận được giữ riêng; sai cấu thành vẫn bị phát hiện dù chênh lệch tổng bằng 0.
- [ ] Bản ghi ngoại tuyến giữ người thao tác, thời điểm thực tế/tiếp nhận, phiên bản đã dùng và số thực thu; chỉ dẫn mới không ghi đè lịch sử nhận tiền.
- [ ] Thông điệp đến muộn ghép đúng lần giao, không tự tạo thu mới hoặc lùi kết quả của kiện khác; trạng thái giao, thu và nộp/chuyển trả tách biệt.
- [ ] Bảng kê tách tiền mặt, điện tử đã xác nhận và khoản chờ; số tiền mặt còn trách nhiệm khớp từng biên nhận bàn giao được hai bên xác nhận.
- [ ] Tiền thừa/thiếu và khoản thu thêm thiếu căn cứ có người xử lý; không tự bù chéo kênh, tạo phụ phí hay giảm quyền hưởng để đóng lệch.
- [ ] Khoản hủy vì chưa thu không sinh hoàn tiền; hoàn thực tế và chuyển trả chỉ được đánh dấu hoàn tất khi có giao dịch và bằng chứng hợp lệ.
- [ ] Bằng chứng giao, thu và bảng kê chỉ cho vai trò được phân quyền xem phần cần thiết; điều chỉnh có người duyệt, lý do và tham chiếu khoản gốc.

## Tổng kết

Điểm mấu chốt không phải chỉ tính ra một con số đúng. Một phân tích tốt cho phép bất kỳ người đối soát được phân quyền nào lần từ tổng tiền về từng khoản, phần hàng, bằng chứng và lần bàn giao, mà không phải đoán “COD” đang được dùng với nghĩa nào. Luôn tách ba câu hỏi: **phải thu ai bao nhiêu**, **thực tế ai đang giữ tiền**, và **cuối cùng ai được hưởng bao nhiêu**.

## Tài liệu tham khảo

Các nguồn chính thức dưới đây dùng để tra cứu khái niệm và đối chiếu quy trình; quy tắc, biểu phí và phiên bản áp dụng phải được xác nhận theo dịch vụ/hợp đồng thực tế, không suy ra từ số liệu học tập.

1. [Vietnam Post — Trang chính thức](https://vnpost.vn/)
   Tra mục dịch vụ phát hàng thu tiền (COD) và điều kiện dịch vụ để xác định tiền thu hộ, phí dịch vụ, trách nhiệm thu và chuyển trả; đối chiếu đúng gói đang dùng.
2. [GHN — Trang chính thức](https://ghn.vn/)
   Tra chính sách thu hộ COD, đối soát/chuyển tiền và bảng giá để phân biệt số thu người nhận với phí vận chuyển, phí phát sinh và khoản quyết toán người bán; không mặc định mọi hợp đồng có cùng quy tắc.
3. [UPU — Liên minh Bưu chính Thế giới](https://www.upu.int/)
   Tra bộ văn kiện Công ước và các quy định về bưu phẩm/bưu kiện, nội dung cash-on-delivery, để tham khảo trách nhiệm và xử lý thu hộ trong bưu chính quốc tế; chỉ áp dụng khi dịch vụ thuộc phạm vi tương ứng.
4. [GS1 — EPCIS Standard](https://www.gs1.org/standards/epcis)
   Tra mô hình sự kiện truy xuất và thông tin thời điểm, đối tượng, địa điểm/ngữ cảnh của sự kiện để phân tích nhật ký quét và bàn giao hàng; EPCIS không tự xác nhận thanh toán hay thay thế bảng kê COD.
