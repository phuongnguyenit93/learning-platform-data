# Phân bổ giá trị bộ hoặc ưu đãi xuống từng thành phần khi cần

> **Trọng tâm bài học:** Xác định đúng phần giá bộ và từng lớp ưu đãi của mỗi thành phần, để giải thích tiền khách trả và số được hoàn khi chỉ trả một phần đơn. **Nguyên tắc cốt lõi:** Mỗi lớp phải khớp tổng, đúng tập nhận và không âm; bản phân bổ đã xác nhận phải giữ ổn định theo từng đơn vị, không được đổi theo giá hiện tại hoặc lần gửi lại yêu cầu.

## Mục tiêu học tập

- Phân biệt giá bộ, khoản giảm, tiền thực trả, nguồn tài trợ và hạn mức hoàn của một thành phần.
- Chọn tập nhận, trọng số và cấp chi tiết phân bổ phù hợp với quyền giao, hủy hoặc trả từng món.
- Tính các lớp giá bộ và voucher có xét số lượng, làm tròn, phần dư và giới hạn giảm.
- Thiết kế bản giải thích tiền và tiêu chí nghiệm thu cho giỏ, xác nhận đơn và hoàn từng phần.
- Kiểm chứng kết quả khi tranh món cuối, gửi lại yêu cầu, thanh toán muộn hoặc nhiều yêu cầu hoàn dùng chung hạn mức.

## 1. Vì sao tổng tiền đúng vẫn chưa đủ?

Một bộ sản phẩm có thể được bán với giá chung, còn kho, giao hàng và đổi trả lại theo từng món. Nếu đơn hàng chỉ lưu “bộ chăm sóc cá nhân: 357.000 đồng”, hệ thống biết cần thu bao nhiêu cho bộ nhưng chưa biết phải hoàn bao nhiêu khi khách trả một món. Lấy giá bán lẻ hiện tại của món đó để hoàn có thể làm tổng hoàn vượt số khách đã trả.

**Phân bổ** là gắn một phần giá trị chung của bộ hoặc ưu đãi vào từng thành phần theo quy tắc đã xác định. Việc này tạo căn cứ xử lý những nghiệp vụ cần nhìn đến thành phần, không tạo thêm khoản thu và cũng không làm thay đổi giá bộ đã chốt.

Trong bài này, đơn vị tiền là đồng Việt Nam, các ví dụ chỉ dùng số nguyên đồng. Mức giá, ưu đãi và chính sách trả hàng đều là giả định học tập của một cửa hàng. Tiền hàng, phí giao hàng và các khoản khác được tách rõ; không suy diễn cách phân bổ trong bài thành quy định về thuế hoặc kế toán.

Phạm vi bài thuộc nghiệp vụ thương mại điện tử: xác định tiền phải trả trên giỏ hàng, quyền dùng từng ưu đãi, giá trị gắn với dòng hàng và hạn mức hoàn khi chỉ trả một phần đơn. Không nhắc lại kỹ thuật BA nền tảng, không xây dựng toàn bộ máy định giá hoặc quy trình kho.

**Câu hỏi trung tâm:** Khi một giá trị đang nằm ở cấp bộ hoặc cấp giỏ hàng, nghiệp vụ nào cần xuống cấp thành phần, xuống đến đâu, và làm sao để cộng lại vẫn khớp với cam kết ban đầu?

## 2. Phân biệt các giá trị trước khi chọn cách chia

### 2.1. Giá bộ, tiền giảm và số tiền phải trả không phải một đại lượng

| Đại lượng | Ý nghĩa trong bài | Ví dụ |
|---|---|---|
| Giá tham chiếu của thành phần | Căn cứ công khai hoặc nội bộ đã chọn để xác định trọng số; cần biết lấy tại thời điểm nào | Bình nước có giá tham chiếu 180.000 |
| Giá trị gốc dùng trong phép tính | Giá tham chiếu nhân số lượng, hoặc căn cứ khác được chính sách chỉ định | Hai bánh xà phòng, mỗi bánh 120.000, tạo cơ sở 240.000 |
| Giá bán bộ | Số tiền hàng của bộ trước những ưu đãi bổ sung ngoài giá bộ | Bộ ba món được bán 357.000 |
| Giá trị giá bộ phân bổ | Phần trong 357.000 gắn vào từng thành phần | Mỗi bánh xà phòng nhận 102.000 |
| Tiền giảm bổ sung phân bổ | Phần voucher hoặc ưu đãi khác làm giảm giá trị vừa tính | Mỗi bánh tiếp tục giảm 17.500 |
| Tiền hàng thực trả của thành phần | Giá trị sau các lớp giá và ưu đãi hợp lệ | Mỗi bánh còn 84.500 |
| Hạn mức hoàn còn lại | Phần trong tiền thực trả chưa hoàn, có xét nghiệp vụ điều chỉnh được chấp thuận | Bánh đã hoàn đủ 84.500 không còn hạn mức |

“Phân bổ giá bộ” chia **số tiền bán bộ** xuống thành phần. “Phân bổ ưu đãi” chia **số tiền giảm** xuống những thành phần đủ điều kiện. Không thực hiện hai phép chia này như hai lần giảm cùng một ưu đãi.

Ví dụ, tổng giá tham chiếu 420.000 và giá bộ 357.000 tương ứng giảm 63.000. Có thể chia trực tiếp 357.000 theo trọng số, hoặc chia 63.000 rồi trừ khỏi giá tham chiếu. Đây là hai cách biểu diễn của **cùng một lớp giá bộ**, không phải hai ưu đãi được cộng dồn. Nếu dùng một cách làm chuẩn, dữ liệu của cách còn lại phải đối chiếu từ kết quả đó để tránh chênh lệch do làm tròn.

### 2.2. Đừng nhầm cấu trúc bộ với dòng tính tiền

Một dòng cha có thể dùng để trình bày “Combo chăm sóc cá nhân”, còn các dòng con là mặt hàng thực tế. Nếu đã gắn toàn bộ tiền bộ vào dòng con, dòng cha chỉ là nút tổng hợp, không được cộng thêm một lần trong tổng tiền đơn.

Ngược lại, có hệ thống giữ tiền ở dòng cha và chỉ lưu bản phân bổ trên các bản ghi tham chiếu của thành phần. Cách đó vẫn được, miễn báo cáo, hoàn tiền và đối soát biết đâu là nguồn tiền chính, đâu là giá trị phân bổ để tra cứu. Một cấu trúc dữ liệu không rõ vai trò rất dễ làm doanh thu hiển thị thành hai lần giá bộ.

Một SKU xuất hiện trong hai bộ khác nhau cũng không tạo quyền gộp mọi đơn vị của SKU thành một nhóm tiền. Mỗi đơn vị phải truy ngược được về bộ, dòng đơn và chính sách giá đã tạo ra giá trị của nó.

## 3. Khi nào cần xuống đến thành phần, khi nào chưa cần?

Không phải mọi combo đều cần một giá hiển thị riêng cho từng món. Nhu cầu phân bổ xuất phát từ nghiệp vụ sử dụng kết quả, không chỉ từ việc trên màn hình có một nút “mua bộ”.

| Tình huống nghiệp vụ | Cấp cần quản lý | Quyết định cần làm rõ |
|---|---|---|
| Bộ đóng gói sẵn, chỉ giao và trả nguyên bộ | Có thể chỉ cần cấp bộ cho trải nghiệm mua | Có nghiệp vụ nội bộ nào vẫn cần giá trị thành phần không? |
| Các món trong bộ được giữ tồn và giao riêng | Thành phần cho số lượng, có thể cần thành phần cho tiền | Nếu thiếu một món, hủy cả bộ hay được xác nhận lại một phần? |
| Cho phép trả một hoặc vài món | Thành phần, thường xuống từng đơn vị có quyền trả độc lập | Tiền thực trả và số đã hoàn của từng đơn vị là bao nhiêu? |
| Voucher chỉ áp dụng cho một số món trong bộ | Thành phần đủ điều kiện | Có được cộng voucher với giá bộ, và cơ sở chia là giá trước hay sau giá bộ? |
| Bộ có nhiều nhà bán hoặc bên tài trợ | Thành phần và nguồn tài trợ | Khoản giảm nào thuộc trách nhiệm bên nào; không dùng nhầm giá trị thanh toán cho mục đích khác |
| Báo cáo cần so sánh hiệu quả từng món | Thành phần theo quy tắc báo cáo được duyệt | Phân bổ quản trị có trùng với căn cứ hoàn tiền hay không? |
| Quà đi kèm có giá tham chiếu nhưng khách không trả tiền | Đơn vị quà cùng liên kết điều kiện nhận | Quà có nhận phần giá bộ không, có phải trả lại khi trả món chính không? |

Cần phân biệt hai sản phẩm khác nhau:

- **Bộ giá cố định:** bán cả tập thành phần với một giá riêng. Cần cách phân bổ số tiền cố định nếu nghiệp vụ đi xuống thành phần.
- **Nhóm được hưởng ưu đãi:** vẫn bán từng món theo giá riêng, nhưng cùng được giảm do đáp ứng điều kiện mua. Cần phân bổ khoản giảm cho tập món đủ điều kiện, không nhất thiết có một dòng bộ tính tiền.

Bài sử dụng bộ giá cố định và voucher bổ sung để minh họa cả hai phép tính. Các kết luận về trả hàng trong ví dụ chỉ đúng với chính sách giả định đã nêu, không áp dụng mặc định cho mọi combo.

## 4. Chốt “hợp đồng phân bổ” trước khi tính

Một mô tả như “chia theo tỷ lệ giá” chưa đủ để nghiệm thu. Hai hệ thống có thể dùng hai mức giá khác nhau, chia trước hoặc sau voucher, rồi vẫn cùng cho rằng mình đã làm đúng.

### 4.1. Chín quyết định nghiệp vụ cần có

1. **Giá trị cần chia:** giá bán bộ, một khoản giảm xác định, phí chung hay một đại lượng khác. Không trộn các loại tiền vào cùng một con số.
2. **Tập được nhận:** thành phần nào thuộc bộ; quà, phí giao hàng và sản phẩm bị loại có được nhận phần nào không.
3. **Đơn vị nhận:** dòng có số lượng, từng đơn vị hàng, hoặc nhóm đơn vị luôn xử lý cùng nhau.
4. **Căn cứ trọng số:** giá bán lẻ đã chốt, giá sau ưu đãi trước đó, chia đều hoặc giá trị cố định theo chính sách. Nếu phục vụ hoàn tiền, không dùng giá vốn một cách ngầm định.
5. **Thứ tự các lớp:** áp giá bộ trước voucher hay ngược lại; điều kiện được hưởng ưu đãi được kiểm tra ở bước nào.
6. **Giới hạn:** phần giảm không được lớn hơn cơ sở tiền còn lại của món; có cần chia tiếp phần vượt trần cho món khác hay không.
7. **Đơn vị và làm tròn:** dùng đồng, quy tắc chia phần dư, thứ tự nhận phần dư và tính ổn định khi tính lại cùng đầu vào.
8. **Thời điểm chốt:** lúc xác nhận giá nào trở thành bản được khách đồng ý, và khi nào giỏ hàng phải xin xác nhận giá mới.
9. **Sử dụng sau bán:** dữ liệu nào dùng cho trả một phần, hủy một phần, đối soát và xử lý yêu cầu gửi lại.

### 4.2. Một mẫu chính sách có thể kiểm thử

| Thuộc tính | Chính sách giả định dùng xuyên suốt ví dụ chính |
|---|---|
| Căn cứ chia giá bộ | Giá tham chiếu từng đơn vị tại lần chốt giá được khách xác nhận |
| Quà tặng | Không tham gia trọng số; tiền hàng thực trả bằng 0 |
| Lớp bổ sung | Voucher được áp sau giá bộ, chỉ cho hai đơn vị xà phòng |
| Cộng dồn | Voucher được phép dùng cùng giá bộ; không có ưu đãi khác |
| Làm tròn | Phần nguyên trước, phần dư theo số lẻ giảm dần; hòa thì theo thứ tự đơn vị ổn định |
| Trả một phần | Được trả riêng từng món chính; hoàn tiền thực trả đã gắn cho đơn vị được chấp nhận trả |
| Điều kiện quà sau trả | Trả đúng chính sách không thu hồi quà; không thu lại ưu đãi chỉ vì tổng tiền còn giữ giảm |
| Phí giao hàng | Theo dõi ngoài tiền hàng; ví dụ trả tự nguyện không hoàn 18.000 phí giao ban đầu |
| Lưu giữ | Giữ bản giá, điều kiện áp dụng và bản phân bổ gắn với phiên bản đơn đã xác nhận |

Quyền giữ quà và quyền trả từng món ở bảng này là lựa chọn của tình huống. Nếu doanh nghiệp chọn “chỉ trả nguyên bộ” hoặc có điều kiện thu hồi quà, phải công bố và mô hình hóa nhánh đó riêng; không lấy một công thức phân bổ để tự tạo ra chính sách mới.

## 5. Quy trình tính và các điều kiện phải bảo toàn

### 5.1. Trình tự ở cấp nghiệp vụ

```mermaid
flowchart TD
    A["Giỏ hàng và số lượng thành phần"] --> B["Kiểm tra bộ và điều kiện ưu đãi"]
    B --> C{"Đủ dữ kiện và quyền áp dụng?"}
    C -->|"Không"| D["Không chốt phân bổ; nêu lý do"]
    C -->|"Có"| E["Chốt tập nhận và trọng số"]
    E --> F["Phân bổ giá bộ"]
    F --> G["Phân bổ từng ưu đãi bổ sung đúng thứ tự"]
    G --> H["Làm tròn, kiểm tra tổng và giới hạn"]
    H --> I{"Giá và số lượng vẫn có thể xác nhận?"}
    I -->|"Không"| J["Tính lại hoặc xin khách xác nhận thay đổi"]
    I -->|"Có"| K["Lưu bản giá và bản phân bổ đã chốt"]
    K --> L["Dùng cho thu tiền, hủy và trả hàng theo quyền"]
    L --> M["Theo dõi số đã hoàn, giữ hạn mức còn lại"]
```

Sơ đồ không có nghĩa là phân bổ tiền sẽ tự giữ được hàng. Kiểm tra tồn, giữ chỗ và xác nhận đơn là những ràng buộc phải phối hợp với giá; phép chia tiền chỉ xác định giá trị của một cấu hình mua cụ thể.

### 5.2. Những đẳng thức cần giữ

Với `P` là giá bán bộ và `aᵢ` là giá trị của từng đơn vị nhận phần giá bộ:

```text
Tổng aᵢ của các đơn vị thuộc bộ = P

Với ưu đãi k có số tiền giảm hợp lệ Dₖ:
Tổng dₖᵢ của các đơn vị đủ điều kiện = Dₖ
Đơn vị không đủ điều kiện có dₖᵢ = 0

Tiền hàng thực trả đơn vị i: nᵢ = aᵢ - Tổng dₖᵢ
nᵢ >= 0

Tiền hàng thực trả của đơn = Tổng nᵢ
Tổng phải thanh toán = Tiền hàng thực trả + phí và khoản thu riêng - khoản bù riêng hợp lệ
```

Các công thức này dùng trường hợp giá bộ là lớp đầu và các khoản giảm bổ sung đều được trừ sau đó. Với sản phẩm không thuộc bộ, `aᵢ` là giá hợp lệ của đơn vị đó trước các lớp giảm đang xét. Không gộp một khoản đã nằm trong `aᵢ` vào `dₖᵢ` thêm lần nữa.

Tổng hạn mức hoàn tiền hàng không lớn hơn tiền hàng thực trả đã thu. Nếu cần trả thêm phí giao hàng hoặc bồi thường, phải có loại khoản riêng và căn cứ riêng, không sửa giá gốc của thành phần để làm cho phép hoàn “vừa đủ”.

### 5.3. Trọng số và số lượng

Gọi `bᵢ` là cơ sở dương của một đơn vị và `B = Tổng bᵢ` trên tập nhận. Phần chia lý tưởng của đơn vị là:

```text
Phân bổ giá bộ:    xᵢ = P × bᵢ / B
Phân bổ khoản giảm: yᵢ = D × bᵢ / B
```

Nếu tính ở cấp dòng có số lượng `q`, trọng số dòng phải phản ánh `q × cơ sở mỗi đơn vị`. Chia tổng dòng xuống đơn vị phải theo cùng quy tắc làm tròn và được lưu lại khi đơn vị có thể được trả riêng.

Ví dụ, hai đơn vị giá tham chiếu 120.000 mỗi đơn vị phải có tổng trọng số 240.000, không phải 120.000. Coi “mỗi dòng một phiếu” sẽ làm sai tỷ lệ chỉ vì khách bấm tăng số lượng thay vì thêm một dòng mới.

Nếu mọi trọng số đều bằng 0, công thức tỷ lệ không xác định. Phải dùng quy tắc dự phòng đã được duyệt như chia đều trên tập hợp lệ hoặc dừng chốt giá; không tự chuyển sang chia đều trong một nhánh không có mô tả nghiệp vụ.

## 6. Làm tròn, phần dư và giới hạn giảm

### 6.1. Một đồng cuối cùng thuộc về ai?

Trong bài, dùng cách **phần dư lớn nhất**: tính phần chia chính xác, lấy phần nguyên xuống cho từng đơn vị rồi phát số đồng còn thiếu theo phần lẻ giảm dần. Nếu bằng nhau, ưu tiên thứ tự đơn vị ổn định đã lưu. Đây là lựa chọn của bài, không phải quy tắc bắt buộc cho mọi nền tảng.

Ví dụ độc lập: chia giá bộ 100.000 cho ba đơn vị A, B, C có trọng số bằng nhau, thứ tự ổn định A trước B trước C.

| Đơn vị | Giá trị lý tưởng | Phần nguyên | Phần dư nhận thêm | Giá trị đã chốt |
|---|---:|---:|---:|---:|
| A | 33.333 + 1/3 | 33.333 | 1 | 33.334 |
| B | 33.333 + 1/3 | 33.333 | 0 | 33.333 |
| C | 33.333 + 1/3 | 33.333 | 0 | 33.333 |
| **Tổng** | **100.000** | **99.999** | **1** | **100.000** |

Không làm tròn gần nhất độc lập từng dòng rồi mặc kệ tổng thiếu một đồng. Cũng không giao phần dư cho “dòng đầu đang hiển thị”, vì sắp xếp lại giao diện sẽ đổi giá trị hoàn của một món đã mua.

Nếu ba đơn vị cùng SKU có thể trả riêng, lưu được A, B, C hoặc một cách định danh tương đương. Cần biết đơn vị nhận 33.334 đã được hoàn hay chưa. Không tính lại “100.000 chia 3” ở mỗi yêu cầu trả rồi bỏ qua lịch sử.

### 6.2. Giảm đến hết tiền, không giảm âm

Một ưu đãi chỉ được giảm trong giới hạn tiền của tập đủ điều kiện ở lớp đang xét. Với một voucher danh nghĩa 50.000 nhưng tập áp dụng chỉ còn 40.000, doanh nghiệp phải chọn một chính sách rõ ràng:

- Chấp nhận giảm thực tế 40.000 và không chuyển 10.000 sang món bị loại; hoặc
- Không cho áp voucher vì không thỏa điều kiện tối thiểu đã công bố.

Không được giữ tên “voucher 50.000” nhưng tạo dòng âm hoặc âm thầm chuyển phần thừa sang quà tặng. Nếu có trần giảm riêng từng thành phần, phải xác định có phân bổ lại phần dư cho các thành phần còn đủ điều kiện hay không. Khi cho phép phân bổ lại, chỉ chia trong tập còn dư hạn mức và tiếp tục bảo toàn tổng khoản giảm thực tế; không mở rộng tập nhận.

Chia giá bộ và chia ưu đãi có thể sinh phần dư ở các lớp khác nhau. Mỗi lớp phải khớp tổng của chính nó; kết quả tiền thực trả được tính từ các giá trị đã chốt, không từ những số tỷ lệ đã làm tròn để hiển thị.

## 7. Ví dụ hoàn chỉnh: bộ ba món từ giỏ hàng đến hoàn một phần

### 7.1. Dữ kiện trước khi tính

Cửa hàng bán bộ `SET-01` gồm:

- Hai bánh xà phòng cùng SKU `SOAP`, giá tham chiếu tại lần chốt là 120.000 mỗi bánh, định danh đơn vị `SOAP-01`, `SOAP-02`.
- Một bình nước `BOTTLE-01`, giá tham chiếu 180.000.
- Giá bán bộ ba món là **357.000**, không bao gồm phí giao hàng.
- Voucher `SOAP35` giảm **35.000** cho hai bánh xà phòng, được cộng với giá bộ. Cơ sở chia voucher là giá trị xà phòng **sau phân bổ giá bộ**, không phải giá bình nước.
- Một túi quà `GIFT-01` có giá tham chiếu nếu bán riêng là 40.000 nhưng được tặng, tiền thực trả 0; không nằm trong trọng số của bộ 357.000.
- Phí giao hàng **18.000**, không được voucher giảm; không có khoản thu khác trong ví dụ.
- Chính sách trả theo bảng ở mục 4: cho trả riêng món chính; hoàn tiền thực trả của đơn vị; không thu hồi quà hoặc tính lại ưu đãi chỉ vì trả đúng chính sách.

Để theo dõi đầu-cuối, dùng một kho có khả dụng ban đầu `SOAP=4`, `BOTTLE=1`, `GIFT=1`, chưa có giữ chỗ khác. Đơn `O-104` dùng yêu cầu mua `BUY-104`, bản giá `PRICE-01`; các mã này là định danh minh họa. Chính sách tình huống yêu cầu giữ đủ hai xà phòng, một bình và một quà trước khi xác nhận đủ bộ; nếu bất kỳ món nào không giữ được thì không duy trì giữ dở cho một bộ bị từ chối. Khách thanh toán trước, chỉ giao khi khoản thu đã được xác nhận thành công.

Nhánh thành công dưới đây chỉ dùng bản giá làm căn cứ thu/hoàn sau khi bộ đã được xác nhận với đầy đủ các thành phần và quyền dùng voucher. Tính ra một bản phân bổ trên giỏ chưa đáp ứng điều kiện đó.


### 7.2. Bước 1: phân bổ giá bộ

Tổng cơ sở của ba món chính là `120.000 + 120.000 + 180.000 = 420.000`. Trọng số hai bánh lần lượt là `2/7`, `2/7`; bình nước là `3/7`.

| Đơn vị | Giá tham chiếu | Phần giá bộ được gắn | Giảm do giá bộ so với tham chiếu |
|---|---:|---:|---:|
| SOAP-01 | 120.000 | 102.000 | 18.000 |
| SOAP-02 | 120.000 | 102.000 | 18.000 |
| BOTTLE-01 | 180.000 | 153.000 | 27.000 |
| **Tổng món chính** | **420.000** | **357.000** | **63.000** |

Ví dụ này không phát sinh phần lẻ. Túi quà không được cộng 40.000 vào mẫu số 420.000: thêm nó vào sẽ chuyển một phần tiền khách trả sang quà, trái với chính sách “quà không nhận phần giá bộ”.

### 7.3. Bước 2: phân bổ voucher đúng tập nhận

Tập đủ điều kiện voucher gồm đúng `SOAP-01`, `SOAP-02`. Tổng cơ sở là `102.000 + 102.000 = 204.000`; mỗi đơn vị nhận `35.000 × 102.000 / 204.000 = 17.500` tiền giảm.

| Đơn vị/khoản | Giá trị sau lớp giá bộ | Giảm thêm SOAP35 | Tiền hàng thực trả | Có thể là căn cứ hoàn tiền hàng? |
|---|---:|---:|---:|---|
| SOAP-01 | 102.000 | 17.500 | 84.500 | Có, khi được chấp nhận trả |
| SOAP-02 | 102.000 | 17.500 | 84.500 | Có, theo đơn vị còn quyền |
| BOTTLE-01 | 153.000 | 0 | 153.000 | Có |
| GIFT-01 | 0 | 0 | 0 | Không tạo hoàn tiền hàng |
| **Tổng tiền hàng** | **357.000** | **35.000** | **322.000** | |

Số tiền cần thu là `322.000 + 18.000 = 340.000`. Dòng cha của bộ có thể hiển thị tổng 322.000 sau voucher, nhưng không được cộng nó thêm vào tổng các thành phần.

Tổng lợi ích giá trên ba món chính là `63.000 + 35.000 = 98.000`; cũng bằng `420.000 - 322.000`. Giá tham chiếu 40.000 của quà là thông tin riêng, không được dùng để biến tổng tiền hàng thực trả thành 362.000 hay tạo một khoản hoàn 40.000.

### 7.4. Bước 3: trả một phần mà không định giá lại đơn cũ

Sau khi giao hàng, khách được chấp nhận trả `SOAP-01`. Theo chính sách của ví dụ:

```text
Tiền hàng thực trả SOAP-01               = 84.500
Đã hoàn cho SOAP-01 trước yêu cầu này    =      0
Hoàn tiền hàng lần này                  = 84.500
Hạn mức tiền hàng còn lại toàn đơn      = 322.000 - 84.500 = 237.500
```

Khách vẫn giữ `SOAP-02`, bình nước và túi quà. Giá trị tiền hàng còn giữ là `84.500 + 153.000 = 237.500`; phí giao 18.000 không hoàn trong nhánh trả tự nguyện này. Tổng tiền cửa hàng còn giữ từ khoản khách đã trả là `340.000 - 84.500 = 255.500`, trong đó có phí giao hàng.

Nếu sau đó khách được chấp nhận trả tiếp hai món chính còn lại, tiền hàng hoàn tiếp là `84.500 + 153.000 = 237.500`. Tổng các lần hoàn tiền hàng là 322.000, không phải 357.000 và càng không phải 420.000. Phí giao vẫn theo quyết định riêng đã nêu.

Nếu khách gửi lại cùng yêu cầu trả `SOAP-01` do mất kết nối, kết quả phải phản ánh cùng lần hoàn 84.500 đã được ghi nhận, không tạo thêm 84.500. Nếu là một yêu cầu mới nhưng vẫn đòi trả chính đơn vị đã hoàn đủ, hạn mức còn lại của đơn vị bằng 0 và không được hoàn thêm.

### 7.5. Bước 4: tách tiền khách được hoàn khỏi nguồn tài trợ

Giả sử cửa hàng chịu 63.000 phần giảm giá bộ, còn nền tảng tài trợ 35.000 voucher. Đó là chiều thông tin bổ sung, không phải tiền phải trả thêm của khách:

| Đơn vị | Giảm do cửa hàng chịu | Giảm voucher nền tảng tài trợ | Tổng giảm |
|---|---:|---:|---:|
| SOAP-01 | 18.000 | 17.500 | 35.500 |
| SOAP-02 | 18.000 | 17.500 | 35.500 |
| BOTTLE-01 | 27.000 | 0 | 27.000 |
| **Tổng** | **63.000** | **35.000** | **98.000** |

Khách trả `SOAP-01` vẫn có căn cứ hoàn 84.500 theo chính sách của ví dụ. Việc 17.500 tài trợ được thu hồi, giữ lại hay đối soát thế nào giữa các bên là một quy tắc khác cần được duyệt. Không cộng 17.500 đó vào tiền khách nhận; cũng không trừ nó thêm một lần khỏi 84.500.

### 7.6. Đặc tả đầu-cuối có thể dùng để nghiệm thu

Bảng sau nối các phép tính ở trên thành một nhánh thành công. “Khả dụng” là lượng còn có thể hứa cho khách khác; “đã thu” chỉ ghi khoản thu được xác nhận, không phải số tiền đang yêu cầu thanh toán. Việc trả hàng ở cuối không tự quyết định có nhập lại tồn bán được hay không; quyết định chất lượng hàng trả là một kết quả riêng.

| Chặng | Kết quả đơn và lượng hàng | Kết quả tiền phải đối chiếu |
|---|---|---|
| Xem giỏ | Một SET-01 và một quà dự kiến; chưa giữ tồn | Bản dự kiến: 84.500 / 84.500 / 153.000 / 0; hàng 322.000, phí 18.000 |
| Gửi BUY-104 và giữ đủ | Giữ SOAP=2, BOTTLE=1, GIFT=1; khả dụng còn 2/0/0 | Chốt PRICE-01 và phiên bản đơn O-104; phải thu 340.000, chưa mặc định đã thu |
| Nhận lại BUY-104 cùng dữ kiện | Trỏ về đúng O-104, không giữ thêm; khả dụng vẫn 2/0/0 | Không dùng voucher hoặc tạo khoản thu thứ hai |
| Thu thành công và giao đủ | Ghi nhận giao đúng hai xà phòng, một bình, một quà; lượng đã giữ được thực hiện đúng một lần | Đã thu 340.000; tiền hàng đã chốt 322.000, phí giao 18.000; chưa hoàn |
| Chấp nhận trả SOAP-01 và hoàn thành chi hoàn | SOAP-01 có kết quả trả riêng, các món còn lại không bị định giá lại | Đã hoàn 84.500; hạn mức hàng còn 237.500; tiền cửa hàng còn giữ 255.500 gồm phí |
| Nhận lại cùng yêu cầu hoàn SOAP-01 | Tra cứu cùng giao dịch hoàn, không ghi một lần trả mới | Tổng đã hoàn vẫn 84.500; không chi lần hai dù phản hồi cũ từng bị chậm |

**Bốn lựa chọn thiết kế và lý do:**

1. **Chốt tiền đến từng đơn vị có quyền trả độc lập:** hai bánh cùng SKU vẫn có định danh SOAP-01 và SOAP-02. Nhờ vậy, một đồng phần dư hoặc lần hoàn trước không bị mất dấu khi khách chỉ trả một bánh.
2. **Lưu lớp giá bộ và voucher riêng:** 102.000 là phần giá bộ của mỗi bánh, 17.500 là giảm bổ sung; không lấy tổng lợi ích 35.500 trừ thêm khỏi 84.500. Cách lưu này vừa giải thích tổng 322.000 vừa kiểm tra đúng phạm vi SOAP35.
3. **Đóng băng phiên bản đã chấp nhận, tách tiền và lượng:** PRICE-01 vẫn giải thích được số tiền ngay cả khi kho hết bình hoặc giá danh mục đổi. Nhưng bản giá đó không tạo quyền giữ bình; đơn chỉ đi tiếp khi điều kiện giữ đủ được đáp ứng.
4. **Theo dõi khoản thu, lần hoàn và hạn mức đang sử dụng:** cùng một định danh gửi lại trả cùng kết quả; hai yêu cầu mới cùng đòi một đơn vị vẫn không được vượt tiền thực trả. Trạng thái chi chưa rõ phải được xác minh thay vì tự giải phóng hạn mức để chi tiếp.

**Nhánh ngoại lệ độc lập:** các nhánh sau thay thế nhánh thành công, không cộng số hoàn vào lịch sử trả SOAP-01 ở trên.

- **Khách khác giữ bình cuối trước BUY-104:** khả dụng bình bằng 0; không xác nhận O-104 là đủ bộ, không biến 153.000 của bình thành tiền của hai bánh. Giữ dở nếu có phải được kết thúc theo chính sách đã nêu; chưa thu thì không ghi hoàn tiền như thể đã thu. Nếu khách chọn cấu hình khác, lập bản giá mới và xin xác nhận, không ghi đè PRICE-01.
- **Giữ hàng hết hạn, sau đó mới xác nhận đã thu 340.000:** bản giữ cũ không tự sống lại. Trong nhánh này, cửa hàng xác minh không còn đủ hàng và chọn hủy toàn bộ, chưa giao gì; chính sách tình huống hoàn toàn bộ khoản đã thu **340.000, gồm 322.000 tiền hàng và 18.000 phí giao chưa thực hiện**. Khoản 18.000 không hoàn ở mục 7.4 chỉ dành cho trả tự nguyện sau giao, không áp vào nhánh hủy chưa giao này. Trước khi bên thanh toán xác nhận hoàn, phải thể hiện “đang hoàn/cần xác minh” cùng hạn mức đã được bảo vệ, không ghi đã hoàn chỉ vì đã gửi lệnh.

Bộ tiêu chí Given–When–Then dưới đây là đầu ra đặc tả của case. GWT-01 đến GWT-05 đi theo nhánh thành công; GWT-06 đến GWT-08 là các phép thử độc lập bắt đầu từ điều kiện riêng trong cột Given.

| Mã | Given: điều kiện trước | When: sự kiện | Then: kết quả quan sát được |
|---|---|---|---|
| GWT-01 | Giỏ SET-01 hợp lệ, SOAP35 được phép cộng dồn, chưa có giữ tồn | Tính giá dự kiến | Ba món chính nhận giá bộ 102.000/102.000/153.000; chỉ SOAP nhận giảm 17.500 mỗi bánh; phải thu 340.000; chưa báo đã giữ hàng |
| GWT-02 | Khả dụng SOAP/BOTTLE/GIFT là 4/1/1, BUY-104 chưa xử lý | Chấp nhận mua và giữ đủ | Một O-104 gắn PRICE-01; giữ 2/1/1, khả dụng còn 2/0/0; dữ liệu tiền khớp GWT-01 |
| GWT-03 | BUY-104 đã tạo O-104, cùng dữ kiện được gửi lại | Nhận lại yêu cầu | Cùng đơn và bản phân bổ; không giữ thêm, không tiêu voucher hay thu thêm |
| GWT-04 | O-104 đã thu thành công 340.000, giao đủ, chưa hoàn | Chấp nhận trả SOAP-01 và hoàn thành chi hoàn | Chi 84.500 đúng đơn vị; hạn mức hàng còn 237.500; không thu hồi quà hoặc phân bổ lại đơn |
| GWT-05 | SOAP-01 đã hoàn đủ theo GWT-04 | Nhận lại yêu cầu hoàn cũ hoặc yêu cầu mới cho cùng đơn vị | Yêu cầu cũ có kết quả cũ; yêu cầu mới không có hạn mức; tổng chi cho SOAP-01 vẫn 84.500 |
| GWT-06 | Cùng giỏ, bình cuối đã được giữ cho khách khác; chưa thu | BUY-104 xin xác nhận | Không xác nhận đủ bộ; không chuyển 153.000 sang SOAP, không để giữ dở của bộ bị từ chối |
| GWT-07 | Giữ O-104 hết hạn, xác minh thu muộn 340.000, không đủ hàng, chưa giao; nhánh hủy toàn bộ được chọn | Xử lý thông báo thanh toán muộn, kể cả khi gửi lại | Không khôi phục giữ cũ; một hồ sơ hoàn toàn bộ 340.000 gắn khoản thu; chỉ ghi hoàn tất khi có xác nhận chi hoàn |
| GWT-08 | SOAP-01 chưa hoàn, tiền đã thu đủ; hai yêu cầu mới cùng muốn hoàn đơn vị này | Hai tác vụ xử lý đồng thời | Tổng đã chi cộng phần hạn mức đang sử dụng không vượt 84.500; tác vụ còn lại không tự lấy thêm 84.500 |


## 8. Quà tặng, điều kiện ưu đãi và thay đổi cấu hình bộ

### 8.1. “Quà có giá bán lẻ” không đồng nghĩa “quà nhận tiền phân bổ”

Có ít nhất hai cách thiết kế khác nhau, cần gọi đúng tên:

- **Quà thật sự có tiền thực trả bằng 0:** không nhận phần giá bộ và không có tiền hàng để hoàn khi trả riêng quà. Số lượng quà vẫn phải quản lý để giao đúng quyền lợi khách.
- **Một bộ có tất cả thành phần cùng nhận giá trị:** doanh nghiệp phân bổ giá bộ cho mọi món theo quy tắc được công bố phù hợp. Một món được quảng bá nổi bật không tự động có giá trị phân bổ bằng 0; nhưng cách thể hiện với khách phải nhất quán với chính sách bán và trả.

Không dùng cách thứ hai âm thầm ở hậu trường rồi vẫn thông báo rằng trả quà không ảnh hưởng bất kỳ khoản hoàn nào. Bài xuyên suốt chọn cách thứ nhất.

### 8.2. Nhánh thu hồi ưu đãi phải tách khỏi phép chia gốc

Nếu chính sách khác quy định trả một phần làm mất điều kiện quà hoặc ưu đãi, cần mô tả riêng: điều kiện kiểm tra là gì, khách được chọn trả lại quà hay không, khoản điều chỉnh nào được phép, mức tối đa bao nhiêu và cách thông báo. Không tự lấy giá bán lẻ hiện tại của quà để khấu trừ.

Ví dụ độc lập, không cộng vào số liệu mục 7: một đơn vị có tiền hàng thực trả 80.000 và chưa từng hoàn. Chính sách tình huống đã được chấp thuận cho phép giữ quà khi trả món chính, với khoản điều chỉnh cố định 20.000 được khách đồng ý trước khi mua. Nếu đủ điều kiện áp khoản này, hiển thị `hoàn gốc 80.000 - điều chỉnh 20.000 = chi trả 60.000` cùng căn cứ; không viết đè tiền thực trả ban đầu của đơn vị thành 60.000. Nếu khách trả quà theo lựa chọn được phép thì không áp khoản điều chỉnh. Bất kỳ yêu cầu thu thêm tiền vượt khoản được hoàn phải đi theo chính sách và sự chấp thuận riêng, không biến hoàn tiền thành số âm.

Mục đích của nhánh này là phân biệt **giá trị lịch sử** với **điều chỉnh quyền lợi sau bán**, không khuyến nghị mặc định thu hồi ưu đãi.

### 8.3. Thay một món không có nghĩa là giữ nguyên mọi tỷ lệ

Trước khi xác nhận đơn, đổi bình nước sang loại khác có thể đổi thành phần, trọng số, giá bộ và điều kiện voucher. Cần tính trên cấu hình mới và cho khách xác nhận tổng mới nếu thay đổi cam kết. Không giữ bản phân bổ cũ chỉ vì tên combo không đổi.

Sau khi xác nhận đơn, nếu hết một món, không được tự xóa dòng rồi chia lại toàn bộ 357.000 lên các món còn giao để vẫn thu đủ giá bộ. Có thể hủy cả bộ, thay thế có chấp thuận, hoặc cho nhận một phần theo chính sách; mỗi lựa chọn có tác động giá và quyền lợi khác nhau cần được chốt. Bản lịch sử phải giữ để giải thích vì sao khoản thu/hoàn thay đổi.

## 9. Dữ liệu cần giữ để kết quả còn dùng được sau checkout

Không nhất thiết thiết kế một bảng kỹ thuật riêng cho mọi mục dưới đây. Điều cần đạt là khi tra cứu một yêu cầu hoàn, có thể nối lại đúng giao dịch, đúng thành phần và đúng căn cứ mà không đọc giá niêm yết hiện tại.

| Nhóm thông tin | Tối thiểu cần truy được | Vì sao liên quan đến phân bổ |
|---|---|---|
| Định danh mua | Đơn, phiên bản đơn đã xác nhận, dòng bộ, dòng thành phần, đơn vị hoặc nhóm đơn vị | Phân biệt cùng SKU ở nhiều bộ hoặc nhiều lần mua |
| Cấu hình | Thành phần, số lượng, quan hệ với quà và bộ | Không chia tiền của bộ A sang món thuộc bộ B |
| Bản giá | Tiền tệ, độ chính xác, giá bộ, giá tham chiếu và thời điểm chốt | Không định giá lại đơn cũ bằng danh mục mới |
| Tập áp dụng | Món đủ điều kiện, món bị loại, lý do, thứ tự lớp ưu đãi | Giải thích tại sao bình nước không nhận voucher xà phòng |
| Kết quả từng lớp | Phần giá bộ, từng khoản giảm, phần dư đã cấp, tiền thực trả | Kiểm tra tổng và giải thích được một đồng chênh |
| Quy tắc | Phiên bản cách chia, cách làm tròn, chính sách trả/điều chỉnh đã áp dụng | Khôi phục đúng cam kết lịch sử |
| Thanh toán và hoàn | Khoản đã thu được phân biệt với tiền chỉ đang yêu cầu thu, số hoàn đã hoàn tất hoặc đang giữ hạn mức | Không hoàn vượt số thu hoặc hoàn trùng khi yêu cầu chạy đồng thời |
| Nguồn tài trợ | Bên chịu từng lớp giảm và liên kết đối soát | Không dùng nhầm khoản tài trợ làm tiền hoàn thêm cho khách |

Một bản giải thích ở cấp đơn vị có thể trình bày như sau. Đây là mẫu nghiệp vụ để đọc hiểu, không phải giao thức tích hợp bắt buộc:

```text
Đơn đã xác nhận: O-104, phiên bản 1
Bộ: SET-01 / phiên mua B-01
Đơn vị: SOAP-01, SKU SOAP
Tiền tệ: VND, đơn vị tính: đồng
Giá tham chiếu:                     120.000
Giá trị nhận từ giá bộ:             102.000
Giảm bổ sung SOAP35:                 17.500
Tiền hàng thực trả đã chốt:          84.500
Chính sách: trả từng món, không thu hồi quà
Đã hoàn tiền hàng:                  84.500
Hạn mức tiền hàng còn lại:               0
```

Cần giữ cả kết quả đã chốt và căn cứ đủ giải thích; lưu một tỷ lệ `28,57%` không đủ để khôi phục chính xác số tiền theo đồng. Quyền xem chi tiết tài trợ hoặc giá tham chiếu nội bộ có thể khác quyền xem tiền thực trả của khách; phần hiển thị cần phục vụ đúng người sử dụng.

## 10. Tồn kho cuối, yêu cầu gửi lại và hoàn đồng thời

### 10.1. Hai khách cùng mua bộ có món cuối

Giả sử chỉ còn một bình nước, hai khách cùng có giỏ ba món như ví dụ. Cả hai giỏ có thể tính được cùng bản phân bổ dự kiến, nhưng chỉ khách giữ được bình nước hợp lệ mới có thể xác nhận cấu hình đầy đủ theo chính sách bán.

Nghiệm thu phải quan sát được rằng khách không giữ được món cuối không bị tạo một đơn “đủ bộ” với tiền 340.000 như thể vẫn có hàng. Khách đó nhận thông tin không thể xác nhận cấu hình hoặc một lựa chọn mới cần đồng ý. Hai bánh xà phòng không tự gánh thêm phần 153.000 của bình nước. Nếu một khoản thanh toán đã đi trước, phải được xử lý theo nhánh hủy/giải phóng/hoàn phù hợp với trạng thái thực tế; bản phân bổ không được dùng để che việc thu sai cấu hình.

Quà cũng có thể hết trước món chính. Nếu quà là cam kết của lần xác nhận, phải có nhánh xử lý thiếu quà đã được duyệt. Không thay đổi quà thành món nhận tiền để cân lại tổng.

### 10.2. Khách gửi lại yêu cầu đặt hàng

Với cùng một yêu cầu đặt hàng đã được hệ thống xác định là gửi lại và cùng dữ kiện, kết quả phải trỏ về cùng đơn và cùng bản phân bổ đã chốt. Không tạo thêm một bộ, thêm một lần giữ quà, thêm một lần tiêu voucher hoặc một lần thu tiền.

Nếu khách đổi số lượng hoặc nội dung mua, đó không còn là phép “phát lại kết quả cũ” đơn giản. Cần phân biệt yêu cầu mới với yêu cầu gửi lại theo hợp đồng của luồng đặt hàng. Không chấp nhận cùng định danh yêu cầu nhưng lặng lẽ ghi đè giá trị khác lên đơn đã xác nhận.

### 10.3. Hai yêu cầu hoàn tranh cùng hạn mức

Nếu hai tác vụ cùng kiểm tra `SOAP-01` còn 84.500 rồi cùng chi 84.500, tổng phân bổ ban đầu dù chính xác vẫn không bảo vệ được hạn mức. Nghiệp vụ cần bảo đảm cùng đơn vị và cùng khoản thu không bị dùng hai lần: một yêu cầu đang thực hiện phải được phản ánh trong hạn mức khả dụng hoặc trong cơ chế kiểm soát tương đương.

Khi một lần chi hoàn thất bại rõ ràng, trạng thái và hạn mức cần được khôi phục theo kết quả được xác minh; không vừa coi đã hoàn để chặn khách vĩnh viễn, vừa cho retry tạo thêm khoản chi không liên kết. Nếu kết quả thanh toán chưa rõ, phải giữ trạng thái cần xác minh, không giả định thất bại chỉ vì chưa nhận được phản hồi.

## 11. Tiêu chí nghiệm thu theo kết quả nhìn thấy được

Các ca dưới đây dùng chính sách và số liệu mục 7 trừ khi nêu dữ kiện khác. Những ca độc lập không được cộng dồn lịch sử với nhau.

| Mã | Điều kiện và hành động | Kết quả cần quan sát |
|---|---|---|
| PB-01 | Tạo bộ hai xà phòng và một bình nước | Giá trị phân bổ lần lượt 102.000, 102.000, 153.000; tổng 357.000 |
| PB-02 | Áp SOAP35 lên bộ hợp lệ | Chỉ hai xà phòng giảm 17.500 mỗi đơn vị; bình nước giảm 0 |
| PB-03 | Thêm túi quà có giá tham chiếu 40.000 | Quà tiền thực trả 0; tổng cơ sở chia vẫn 420.000; tiền hàng vẫn 322.000 |
| PB-04 | Tính tổng checkout với phí giao 18.000 | Tổng cần thu 340.000; không giảm hoặc phân bổ lại phí giao vào món chính |
| PB-05 | Dòng cha và các dòng con cùng được hiển thị | Tổng tiền không cộng hai lần; người xem hiểu 322.000 của dòng cha là tổng hợp |
| PB-06 | Chia 100.000 cho ba đơn vị bằng nhau, thứ tự A/B/C | A=33.334; B=C=33.333; tổng 100.000 |
| PB-07 | Đổi thứ tự hiển thị C/B/A ở cùng bản đã chốt | Phần dư vẫn thuộc A; giá trị của từng đơn vị không đổi |
| PB-08 | Tăng số lượng xà phòng từ một lên hai ở cấu hình hợp lệ | Trọng số phản ánh đủ hai đơn vị; không coi dòng số lượng hai như chỉ một đơn vị |
| PB-09 | Voucher danh nghĩa vượt tiền còn lại của tập nhận | Theo đúng nhánh trần giảm đã công bố; không âm tiền, không chuyển phần thừa sang món bị loại |
| PB-10 | Cấu hình có mọi trọng số bằng 0 | Không chia cho 0; dùng đúng dự phòng đã duyệt hoặc từ chối chốt có lý do |
| PB-11 | Hai bộ có cùng SKU nhưng giá và quyền voucher khác nhau | Phân bổ và lịch sử hoàn vẫn tách theo từng bộ/đơn vị, không gộp theo SKU đơn thuần |
| PB-12 | Đổi giá niêm yết hoặc quy tắc voucher sau khi đơn được xác nhận | Bản lịch sử 84.500/84.500/153.000 của đơn cũ không bị thay đổi |
| PB-13 | Chấp nhận trả riêng SOAP-01 lần đầu | Hoàn tiền hàng 84.500, hạn mức tiền hàng toàn đơn còn 237.500; không thu hồi quà |
| PB-14 | Gửi lại đúng yêu cầu hoàn SOAP-01 đã xử lý | Trả kết quả lần xử lý cũ; không chi thêm, không trừ hạn mức lần hai |
| PB-15 | Tạo yêu cầu mới cho SOAP-01 đã hoàn đủ | Không hoàn thêm vì hạn mức đơn vị bằng 0; lý do rõ ràng |
| PB-16 | Hai yêu cầu đồng thời cùng đòi hoàn SOAP-01 | Tổng tiền hàng chi cho đơn vị không vượt 84.500, kể cả khoảng đang chờ xác minh |
| PB-17 | Sau lần trả SOAP-01, trả tiếp hai món chính còn lại | Hoàn thêm 237.500; tổng hoàn tiền hàng 322.000; phí giao tách theo chính sách |
| PB-18 | Hai khách cùng xác nhận khi bình nước chỉ còn một | Không xác nhận đủ bộ cho cả hai; không chuyển phần tiền bình sang xà phòng của người không có hàng |
| PB-19 | Gửi lại cùng yêu cầu đặt hàng đã xác nhận | Cùng đơn, cùng bản phân bổ; không phát sinh thêm giữ tồn, dùng voucher hay thu tiền |
| PB-20 | Cùng định danh yêu cầu nhưng cấu hình khác dữ kiện đã chốt | Không ghi đè lặng lẽ; trả kết quả xung đột hoặc yêu cầu mới theo hợp đồng luồng đặt hàng |
| PB-21 | Hủy/thay thành phần sau khi đã xác nhận | Có nhánh xử lý được duyệt và bản điều chỉnh; không tự chia lại giá bộ cho phần còn lại |
| PB-22 | Đối chiếu giảm do cửa hàng và nền tảng chịu | Hai nguồn là 63.000 và 35.000; tiền hàng khách trả vẫn 322.000, không cộng tài trợ vào hoàn |

Các kết quả tiền tệ cần so sánh ở độ chính xác lưu trữ, không chỉ ở con số đã rút gọn trên màn hình. Thử nghiệm sau bán cần kiểm tra cả số tiền chi, trạng thái và hạn mức còn lại, vì một thông báo “hoàn thành” không chứng minh không có lần chi trùng.

## Lỗi thường gặp và cách sửa

| Biểu hiện sai | Nguyên nhân hoặc hệ quả | Cách sửa cụ thể |
|---|---|---|
| Chia giá bộ rồi lại trừ toàn bộ khoản giảm giá bộ lần nữa | Khách bị tính thấp hơn cam kết, số liệu ưu đãi bị nhân đôi | Giá bộ hoặc giảm giá bộ là một lớp; chọn nguồn chuẩn duy nhất |
| Chia theo số dòng bất kể số lượng | Đổi cách nhập giỏ là đổi số tiền hoàn | Trọng số theo đơn vị hoặc có nhân số lượng rõ ràng |
| Đưa món không đủ điều kiện vào mẫu số voucher | Ưu đãi bị chuyển sai sản phẩm | Lưu tập nhận của từng lớp, không chỉ số tiền tổng |
| Coi giá bán lẻ của quà là tiền khách đã trả | Hoàn tiền cho giá trị chưa thu, hoặc giảm hoàn món chính không có căn cứ | Nêu rõ quà có/không nhận tiền phân bổ |
| Dùng giá hiện tại khi khách trả món cũ | Quyền hoàn đổi theo biến động danh mục | Dùng bản giá và kết quả gắn với phiên bản đơn được chấp nhận |
| Làm tròn độc lập, bỏ phần dư | Tổng con không khớp tổng bộ | Chốt cách phân phần dư và kiểm tra tổng sau từng lớp |
| Giao phần dư theo vị trí màn hình | Đổi sắp xếp là đổi hạn mức hoàn | Dùng thứ tự định danh ổn định đã lưu |
| Chỉ lưu trung bình trên SKU | Mất dấu một đồng dư và lịch sử đơn vị đã trả | Lưu đủ mức chi tiết cho quyền trả độc lập |
| Cộng cả dòng cha và con | Tổng thanh toán hoặc báo cáo gấp đôi | Xác định nút tổng hợp và nút được cộng vào tiền |
| Mất một món rồi giữ nguyên tổng bộ bằng cách tăng giá món còn lại | Khách chịu giá khác mà chưa chấp thuận | Theo nhánh hủy/thay/nhận một phần được duyệt, không tự cân tiền |
| Cộng khoản tài trợ vào tiền khách được hoàn | Hoàn vượt tiền thực trả | Tách quyền khách với trách nhiệm tài trợ giữa các bên |
| Chỉ kiểm tra hạn mức trước hoàn, bỏ qua yêu cầu đồng thời | Hoàn trùng dù mỗi tác vụ riêng đều có vẻ hợp lệ | Quan sát tổng đã chi và đang sử dụng hạn mức trên cùng đơn vị/khoản thu |
| Đổi giá trị thực trả ban đầu để phản ánh thu hồi quà | Không giải thích được tiền lịch sử và điều chỉnh | Giữ giá gốc, ghi điều chỉnh có căn cứ thành khoản riêng |
| Cho rằng chia đúng tiền là đủ để xác nhận đơn | Tạo đơn đủ bộ khi thành phần cuối không được giữ | Kết hợp kiểm tra cấu hình, quyền ưu đãi và kết quả giữ hàng khi chốt |

## Bài thực hành

Bốn bài độc lập, từ tính cơ bản, xử lý phạm vi và chẩn đoán sai lệch đến đặc tả tổng hợp. Mỗi bài chỉ dùng dữ kiện của chính nó, không mang số đã hoàn hay chính sách quà từ bài khác sang.

### Bài 1 — Giá bộ có phần dư một đồng

Một bộ có ba đơn vị X, Y, Z với giá tham chiếu lần lượt 60.000, 30.000, 10.000. Giá bán bộ 70.001. Không có voucher, phí hay quà. Cửa hàng cho phép trả từng đơn vị, hoàn tiền đã phân bổ; dùng phần dư lớn nhất, hòa thì thứ tự X/Y/Z.

Yêu cầu:

1. Tính giá trị lý tưởng và số tiền đã chốt cho từng đơn vị.
2. Nếu trả Z trước, khách nhận bao nhiêu và hạn mức tiền hàng còn lại của bộ là bao nhiêu?
3. Nếu màn hình đổi thứ tự hiển thị thành Z/X/Y, có phân bổ lại phần dư không?

<details>
<summary>Tự đối chiếu bài 1</summary>

Tổng trọng số 100.000. Phần lý tưởng của X là 42.000,6; Y là 21.000,3; Z là 7.000,1. Phần nguyên cộng lại 70.000, còn một đồng. X có phần lẻ lớn nhất nên nhận thêm một đồng.

Kết quả: X=42.001; Y=21.000; Z=7.000; tổng 70.001. Trả Z hoàn 7.000, hạn mức còn lại 63.001. Đổi thứ tự hiển thị không đổi bản đã chốt; X vẫn nhận đồng dư. Không lấy 70.001 chia đều vì căn cứ đã chọn là tỷ lệ 60/30/10.

</details>

### Bài 2 — Voucher chỉ dành cho một thành phần

Một bộ gồm hai đơn vị kem dưỡng A1, A2 có giá tham chiếu 200.000 mỗi đơn vị và một khăn B có giá tham chiếu 100.000. Giá bộ 400.000. Voucher 30.000 chỉ cho A1/A2, được cộng sau giá bộ và chia theo giá trị sau lớp giá bộ. Quà C không tham gia trọng số, tiền thực trả 0. Phí giao 15.000 tách ngoài tiền hàng.

Chính sách giả định: được trả từng món chính, giữ quà, không thu hồi voucher cho lần trả hợp lệ; phí giao không hoàn trong nhánh trả tự nguyện. Không có khoản thu khác và chưa hoàn gì.

Yêu cầu:

1. Tính tiền thực trả của từng món và tổng phải thu.
2. Khi khách trả A2 và khăn B cùng một lần, tiền hàng được hoàn là bao nhiêu? Phần tiền cửa hàng còn giữ là bao nhiêu, gồm những khoản nào?
3. Khách gửi lại cùng yêu cầu hoàn vì chưa thấy phản hồi. Kết quả tiền phải thế nào?

<details>
<summary>Tự đối chiếu bài 2</summary>

Tổng cơ sở 500.000. Giá bộ phân bổ A1=160.000; A2=160.000; B=80.000. Voucher chia 15.000 cho mỗi đơn vị A; B và quà C nhận 0. Tiền thực trả A1=A2=145.000; B=80.000; C=0.

Tiền hàng 370.000; tổng thu 385.000 khi cộng phí giao 15.000. Trả A2 và B hoàn `145.000 + 80.000 = 225.000`. Cửa hàng còn giữ `385.000 - 225.000 = 160.000`, gồm tiền hàng A1 là 145.000 và phí giao 15.000. Quà vẫn theo quyền đã nêu, không thêm khoản trừ ngầm.

Yêu cầu gửi lại phải liên kết cùng lần hoàn 225.000, không chi lần hai. Nếu lần chi chưa rõ kết quả thì trạng thái cần xác minh vẫn phải bảo vệ hạn mức, không tạo hoàn mới chỉ vì phản hồi chậm.

</details>

### Bài 3 — Tìm lỗi trong bản phân bổ và lịch sử hoàn

Một giỏ đủ điều kiện có món M giá 90.000 và món N giá 60.000, không phải bộ giá cố định. Voucher 30.000 chỉ áp dụng cho M; không có ưu đãi khác, quà hay phí. Giá và quyền voucher đã được chốt khi xác nhận. Khách đã được hoàn hợp lệ 60.000 do trả M. N chưa trả. Chính sách hoàn đúng tiền thực trả đã chốt, không tính lại voucher.

Báo cáo hiện tại ghi: “M giảm 18.000, trả 72.000; N giảm 12.000, trả 48.000; tổng 120.000, đúng nên chấp nhận. Lần tiếp theo nếu trả N có thể hoàn 60.000 vì đó là giá mới của N”.

Yêu cầu:

1. Vì sao tổng 120.000 đúng vẫn không chứng minh bản phân bổ đúng?
2. Tiền thực trả và hạn mức còn lại đúng của mỗi món là bao nhiêu theo lịch sử đã cho?
3. Nêu hai kiểm tra sẽ bắt lỗi trước khi chi lần hoàn tiếp theo.

<details>
<summary>Tự đối chiếu bài 3</summary>

Voucher chỉ cho M nên M phải giảm 30.000, thực trả 60.000; N không giảm, thực trả 60.000. Báo cáo đã chia voucher theo tổng giá M/N dù N bị loại. Bảo toàn tổng 120.000 là điều kiện cần, không đủ: còn phải đúng tập nhận.

Sau lần trả M đã hoàn 60.000, hạn mức M=0; N=60.000 và chưa có hoàn. Tổng hạn mức tiền hàng còn lại là 60.000. Nếu được chấp nhận trả N thì căn cứ hoàn là 60.000 **đã chốt**, không phải giá mới, dù hai con số tình cờ trùng nhau ở đề này.

Kiểm tra thứ nhất: mỗi khoản giảm chỉ có giá trị trên tập đủ điều kiện của phiên bản đơn; N phải có giảm bằng 0. Kiểm tra thứ hai: hạn mức hoàn nối đúng đơn vị, bản tiền thực trả và lịch sử hoàn; không dùng bản báo cáo phân bổ sai hay giá danh mục hiện tại. Phát hiện bất nhất phải được xác minh trước khi chi, không sửa âm thầm lịch sử hoàn để khớp báo cáo.

</details>

### Bài 4 — Đặc tả bộ nhiều đơn vị, hai lớp phần dư và hoàn đồng thời

Bộ T gồm A1, A2 cùng SKU A, giá tham chiếu mỗi đơn vị 90.000, và một đơn vị B giá tham chiếu 60.000. Giá bộ là 200.001. Voucher 30.001 chỉ giảm A1/A2, áp sau giá bộ, chia theo tiền của hai A sau lớp giá bộ. Một quà G có tiền thực trả 0 và không tham gia trọng số. Phí giao 10.000 tách ngoài tiền hàng; không có khoản thu khác.

Cả hai lớp dùng phần dư lớn nhất, hòa theo A1/A2/B. Chính sách cho trả riêng món chính, không thu hồi quà hoặc voucher khi trả hợp lệ; không hoàn phí giao trong nhánh tự nguyện sau giao. Khi gửi mua, phải giữ đủ A=2, B=1, G=1; không chấp nhận giữ dở nếu cả bộ thất bại. Đầu vào kho trước cạnh tranh có đúng A=2, B=1, G=1. Chưa có đơn hoặc khoản hoàn nào của bài này.

Yêu cầu đầu ra:

1. Lập bảng A1/A2/B/G có giá bộ phân bổ, voucher phân bổ và tiền thực trả; nêu rõ đơn vị nhận đồng dư ở từng lớp. Tính tiền hàng và tổng phải thu.
2. Viết hai tiêu chí Given–When–Then: hai khách cùng xin mua bộ khi chỉ đủ hàng cho một người; người thắng gửi lại đúng yêu cầu mua. Chỉ rõ lượng giữ và tác động tiền không được lặp.
3. Nhánh thành công độc lập với lần mua thất bại: đơn của người thắng đã thu đủ, giao đủ; khách được chấp nhận trả A1 và B. Tính tiền hoàn, tiền hàng còn lại và tổng tiền cửa hàng còn giữ; hai tác vụ cùng xử lý yêu cầu này không được chi vượt bao nhiêu?
4. Nêu tối thiểu bốn thông tin lịch sử cần đối chiếu trước khi hoàn. Phân biệt phản hồi hoàn chưa rõ kết quả với kết quả thất bại đã được xác nhận; không dùng retry để tạo một lần chi độc lập.

<details>
<summary>Tự đối chiếu bài 4</summary>

**1. Hai lớp làm tròn riêng:** tổng trọng số là 240.000. Giá bộ lý tưởng A1=A2=75.000,375 và B=50.000,25. Phần nguyên tổng 200.000, còn một đồng; hai A hòa phần lẻ nên A1 nhận đồng dư theo thứ tự đã chốt. Kết quả giá bộ là A1=75.001, A2=75.000, B=50.000.

Nền voucher chỉ là `75.001 + 75.000 = 150.001`. Phần lý tưởng của A1 bằng `15.000 + 90.001/150.001`, của A2 bằng `15.000 + 60.000/150.001`; tổng phần nguyên 30.000, còn một đồng cho A1. Không dùng B làm mẫu số và không cho G nhận phần giảm.

| Đơn vị | Giá bộ phân bổ | Voucher phân bổ | Thực trả |
|---|---:|---:|---:|
| A1 | 75.001 | 15.001 | 60.000 |
| A2 | 75.000 | 15.000 | 60.000 |
| B | 50.000 | 0 | 50.000 |
| G | 0 | 0 | 0 |
| **Tổng** | **200.001** | **30.001** | **170.000** |

Tổng phải thu là `170.000 + 10.000 = 180.000`. Đồng dư của lớp giá và lớp giảm được đối chiếu riêng; việc chúng cùng thuộc A1 ở dữ kiện này không cho phép bỏ một lớp.

**2. Hai tiêu chí mẫu:**

- **Given** khả dụng A/B/G là 2/1/1 và chưa có giữ khác; **When** hai khách cùng xin xác nhận đủ bộ T; **Then** chỉ một đơn được giữ A=2, B=1, G=1 và xác nhận đủ bộ với tổng 180.000, khả dụng còn 0/0/0; khách còn lại không có đơn đủ bộ, không chịu khoản thu của một cấu hình chưa được chấp nhận và không còn giữ dở.
- **Given** yêu cầu mua của người thắng đã có đơn và bản phân bổ trên; **When** cùng định danh và dữ kiện được gửi lại; **Then** trả cùng đơn, không giữ thêm A/B/G, không tiêu thêm voucher, không tạo khoản thu thứ hai.

**3. Hoàn một phần:** A1 và B có tiền thực trả `60.000 + 50.000 = 110.000`; hoàn hợp lệ một lần là 110.000. Tiền hàng còn lại của A2 là 60.000; cửa hàng còn giữ `180.000 - 110.000 = 70.000`, gồm 60.000 tiền hàng và 10.000 phí giao. Hai tác vụ không được sử dụng tổng hạn mức vượt 110.000 cho cùng hai đơn vị, và phải tôn trọng từng hạn mức A1=60.000, B=50.000; không chỉ so với tổng hàng 170.000. Quà G không tạo hoàn tiền.

**4. Dữ liệu và trạng thái:** cần ít nhất phiên bản đơn/bản phân bổ đã chốt, định danh A1/B và số lượng được trả, khoản thu thành công 180.000, chính sách phí/ưu đãi, định danh yêu cầu hoàn và lịch sử hoàn/đang dùng hạn mức. Phản hồi chưa rõ giữ trạng thái chờ xác minh và bảo vệ hạn mức đã sử dụng; retry phải nối về cùng lần xử lý. Chỉ khi có bằng chứng thất bại rõ ràng mới xử lý phục hồi hạn mức theo quy tắc, rồi tiếp tục có liên kết; không đánh dấu “đã hoàn” khi mới gửi lệnh, cũng không tự suy ra thất bại từ mất kết nối.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao phân bổ giá bộ và phân bổ phần giảm do chính giá bộ tạo ra không được thực hiện như hai lần giảm liên tiếp?
2. Khi nào lưu tiền đến cấp SKU là chưa đủ, dù hai món có cùng SKU và cùng giá tham chiếu?
3. Một bản phân bổ cộng đúng tổng nhưng cho món bị loại nhận voucher có đạt nghiệm thu không? Cần thêm điều kiện nào ngoài bảo toàn tổng?
4. Nếu mọi trọng số đều bằng 0 hoặc khoản giảm vượt nền còn lại, người phân tích cần chốt quyết định gì trước khi cho hệ thống tính?
5. Vì sao khoản nền tảng tài trợ không tự động cộng vào tiền hoàn của khách, và việc thu hồi quà không nên viết đè tiền thực trả lịch sử?
6. Một thông báo đã thu tiền đến sau hết hạn giữ có đủ để khôi phục quyền mua bộ không? Dữ liệu nào quyết định nhánh xử lý và trạng thái cuối?

<details>
<summary>Đáp án gợi ý câu hỏi tự kiểm tra</summary>

1. Hai cách đó cùng biểu diễn một lớp chuyển giá tham chiếu thành giá bán bộ. Chọn một nguồn chuẩn và đối chiếu cách còn lại; làm cả hai như giảm độc lập sẽ trừ lợi ích giá bộ hai lần.
2. Khi có quyền trả từng đơn vị, phần dư hoặc lịch sử trả riêng có thể khác nhau. Phải truy được giá trị và hạn mức của từng đơn vị hoặc nhóm luôn xử lý chung; một số bình quân trên SKU có thể làm mất một đồng hoặc hoàn nhầm đơn vị đã hết quyền.
3. Không. Cần đúng tập nhận của từng lớp, đúng trọng số, số lượng, thứ tự ưu đãi, giới hạn và bản giá đã chốt; tổng đúng không sửa được việc chuyển quyền lợi sang món bị loại.
4. Với mẫu số 0, chọn dự phòng được phê duyệt hoặc dừng chốt có lý do; không tự chia đều. Với giảm vượt nền, chốt trần thực tế hoặc từ chối theo điều kiện; nếu phân bổ lại thì chỉ trong tập còn đủ điều kiện và còn hạn mức, không tạo tiền âm.
5. Tiền tài trợ là nghĩa vụ giữa các bên, còn hoàn cho khách căn cứ khoản khách thực trả và quyền trả. Thu hồi quà nếu được phép là điều chỉnh riêng có căn cứ; giữ tiền lịch sử để giải thích được cả cam kết cũ lẫn số chi sau điều chỉnh.
6. Không; khoản thu không bảo đảm hàng vẫn còn. Phải đối chiếu trạng thái giữ, khả dụng đủ bộ, khoản thu thực nhận và lựa chọn được duyệt; trong nhánh hủy chưa giao của case, hoàn toàn bộ 340.000 có liên kết và chỉ xác nhận hoàn tất sau kết quả chi hoàn, không theo phản hồi lệnh đơn thuần.

</details>

## Checklist nghiệm thu

- [ ] Xác định rõ đang chia giá bộ hay chia khoản giảm; cùng một lợi ích không bị trừ hai lần.
- [ ] Tập nhận và tập bị loại của từng lớp được lưu; quà/ship không nhận tiền nếu chính sách không cho phép.
- [ ] Trọng số phản ánh đủ số lượng; phân biệt cùng SKU trong những bộ hoặc lần mua khác nhau.
- [ ] Mỗi lớp bảo toàn tổng đúng đến đồng; phần dư có thứ tự ổn định, không phụ thuộc sắp xếp màn hình.
- [ ] Có kết quả kiểm thử mẫu số 0, voucher vượt nền và trần từng món; không xuất hiện tiền thực trả âm.
- [ ] Dòng cha tổng hợp không được cộng thêm vào tổng các dòng con đã nhận toàn bộ tiền.
- [ ] Phiên bản giá, quy tắc và giá trị từng đơn vị vẫn truy được sau khi danh mục hay ưu đãi đổi.
- [ ] Tranh món cuối và gửi lại yêu cầu không tạo bộ đủ hàng giả, giữ tồn, dùng ưu đãi hoặc thu tiền hai lần.
- [ ] Hoàn từng phần dùng đúng bản đã chốt và lịch sử đơn vị; quà 0 đồng không tự tạo tiền hoàn.
- [ ] Hai yêu cầu hoàn đồng thời tính cả phần đang sử dụng hạn mức; phản hồi chưa rõ không được tự mở quyền chi mới.
- [ ] Phí giao, nguồn tài trợ và điều chỉnh thu hồi quyền lợi tách riêng, không viết đè tiền thực trả lịch sử.
- [ ] Thanh toán muộn có nhánh giữ lại hợp lệ hoặc hủy/hoàn được duyệt; trạng thái hoàn tất cần kết quả xác nhận thực tế.

## Ghi nhớ

**Điểm chốt:** Một cách phân bổ tốt không chỉ chia hết tiền. Nó giữ đúng tập thành phần, thứ tự ưu đãi, số lượng và phần dư; lưu được cam kết lịch sử; và giúp giải thích chính xác khách trả bao nhiêu, đã được hoàn bao nhiêu, còn quyền nhận bao nhiêu trên từng phần của đơn.

## Tài liệu tham khảo

Ba nguồn chính thức dưới đây dùng để đối chiếu các khái niệm phân bổ; công thức phần dư, số liệu, quà và quyền trả trong bài là lựa chọn của tình huống học tập, không được suy ra là chính sách chung của các nền tảng.

1. [Shopify Developers: Cart Transform Function API, Weight price algorithm](https://shopify.dev/docs/api/functions/latest/cart-transform#weight-price-algorithm). Tra cứu cách một nền tảng phân bổ giá bộ xuống thành phần theo giá đơn vị nhân số lượng khi không ấn định giá từng thành phần; đối chiếu việc không bỏ sót số lượng trong trọng số.
2. [Shopify Developers: DiscountAllocation](https://shopify.dev/docs/api/admin-graphql/latest/objects/discountallocation). Tra cứu sự khác nhau giữa quy tắc ưu đãi và khoản giảm thực tế đã gắn vào một dòng, cùng liên kết về nguồn tạo ưu đãi để giải thích từng lớp.
3. [commercetools: Cart Discounts](https://docs.commercetools.com/api/projects/cartDiscounts). Tra cứu `DiscountApplicationMode`, tập dòng đủ điều kiện và sự khác nhau giữa chia theo tỷ lệ, chia đều, áp riêng từng dòng; tránh coi các lựa chọn đó là cùng một phép tính.
