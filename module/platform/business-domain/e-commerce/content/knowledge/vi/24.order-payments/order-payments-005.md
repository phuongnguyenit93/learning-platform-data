# Phân biệt giữ hạn mức thanh toán với việc thực sự thu tiền

> **Trọng tâm bài học:** Phân biệt quyền được phép thu với khoản tiền đã thực sự thu để ra quyết định nhận đơn, giao từng kiện và hoàn từng dòng hàng đúng bằng chứng. **Nguyên tắc cốt lõi:** Authorization chỉ cấp quyền có điều kiện; chỉ khoản capture được xác nhận mới làm tăng số đã thu, còn giải tỏa và refund phải tác động đúng phần chưa thu hoặc đã thu.

## Mục tiêu học tập

Sau bài học, người học có thể:

- Phân biệt authorization, lệnh capture, khoản thu, giải tỏa và refund bằng đối tượng cùng bằng chứng tương ứng.
- Tính riêng quyền thu còn hiệu lực, phần dành cho lệnh chưa rõ, tổng đã thu, đã hoàn và thu ròng mà không đếm lặp.
- Thiết kế cửa nhận đơn và bàn giao từng kiện gắn với giá đã chốt, quyền hàng, ưu đãi và điều kiện thanh toán.
- Xử lý yêu cầu gửi lại, capture chưa rõ, quyền hết hạn và hủy cạnh tranh mà không tự tạo khoản thu thừa.
- Kiểm chứng hoàn một phần theo dòng hàng và phân bổ gốc, đồng thời giữ nguyên lịch sử đã dùng quyền thu.

## 1. Đừng dùng một chữ “thành công” cho hai lời hứa khác nhau

Khách vừa xác nhận một đơn 750.000 đồng. Ứng dụng ngân hàng báo số tiền có thể sử dụng giảm đi 750.000 đồng, còn hệ thống bán hàng nhận kết quả cho phép thu sau. Nhân viên hỏi: “Đơn đã trả tiền chưa, có được giao ngay không?”. Nếu câu trả lời chỉ dựa trên một nhãn `SUCCESS`, cửa hàng có thể báo đã thu khi chưa thu, hoàn tiền cho một khoản chưa thu, hoặc giao hàng sau khi quyền thu đã hết hiệu lực.

Bài này phân tích hai sự thật riêng trong thanh toán có tách bước:

- **Giữ hạn mức thanh toán:** nguồn thanh toán đã chấp thuận một quyền thu trong phạm vi, số tiền và thời hạn nhất định. Với thẻ, việc này có thể làm giảm tiền hoặc hạn mức khách được sử dụng, nhưng chưa phải bằng chứng cửa hàng đã thu tiền.
- **Thu tiền:** một giao dịch thu đã được nguồn có thẩm quyền xác nhận theo mô hình phương thức đó. Khi phân tích đơn hàng, đây mới là căn cứ cộng vào số đã thu; vẫn không đồng nghĩa tiền đã được chuyển về tài khoản ngân hàng của cửa hàng.

Phạm vi chính là luồng thẻ tách **authorization** và **capture**. Các từ tiếng Anh được dùng để đối chiếu tài liệu nhà cung cấp, không thay thế định nghĩa nghiệp vụ của hệ thống. Không áp nguyên trạng mô hình này cho COD, chuyển khoản hoặc mọi phương thức trả sau.

Các con số, mã chứng từ và chính sách trong ví dụ là dữ kiện học tập. Chúng không phải thời hạn mặc định, cam kết pháp lý hay khả năng mặc định của một cổng thanh toán.

## 2. Tách đúng đối tượng trước khi đặt trạng thái

### 2.1. Tám khái niệm thường bị nhập làm một

| Khái niệm | Câu hỏi nó trả lời | Không được dùng để kết luận |
| --- | --- | --- |
| Nghĩa vụ phải trả của đơn | Khách đã chấp nhận phải trả bao nhiêu theo phiên bản nào? | Cổng đã giữ hoặc đã thu đúng số đó |
| Yêu cầu thanh toán | Cửa hàng đã yêu cầu khách hoặc nguồn thanh toán làm gì? | Khách đã đồng ý hoặc tiền đã dịch chuyển |
| Xác thực/đồng ý của khách | Khách đã hoàn tất bước cho phép cần thiết chưa? | Mọi bước xử lý tiền phía sau đã thành công |
| Quyền thu đã được chấp thuận | Nguồn cho phép thu tối đa phần nào trong điều kiện nào? | Số được phép đã trở thành số đã thu |
| Lệnh thu | Hệ thống đã đề nghị thực hiện một lần thu cụ thể | Nguồn đã xử lý thành công lệnh đó |
| Khoản thu được xác nhận | Giao dịch thu thực tế được ghi nhận với mã nguồn, số tiền, tiền tệ | Đã giao hàng, hết quyền trả hoặc tiền đã về ngân hàng cửa hàng |
| Giải tỏa phần chưa thu | Quyền thu chưa dùng được kết thúc/giảm theo kết quả có căn cứ | Cửa hàng vừa hoàn lại một khoản đã thu |
| Khoản hoàn | Cửa hàng trả lại tiền trên một khoản thu trước đó theo quyền hoàn hợp lệ | Hàng đã về kho hoặc quyền thu cũ được mở lại |

Một **lần thử trả tiền** có thể tạo một quyền thu rồi không có khoản thu nào. Một quyền thu có thể được dùng theo một hoặc nhiều lần thu nếu phương thức và cấu hình hỗ trợ. Một đơn có thể liên quan nhiều lần thử, nhưng nghĩa vụ của khách không tự nhân lên theo số lần thử.

### 2.2. Ba cách dùng chữ “giữ” phải có nhãn riêng

Trong thương mại điện tử, “giữ” có thể là:

1. **Giữ tồn:** dành số lượng hàng cho một lần mua hoặc một dòng đơn.
2. **Giữ quyền ưu đãi:** dành lượt mã, ngân sách giảm hoặc quyền dùng quà tặng.
3. **Giữ hạn mức thanh toán:** có quyền thu từ nguồn tiền của khách.

Ba quyền này khác chủ thể cấp, khác thời hạn và khác điều kiện sử dụng. Giữ được tiền không chứng minh đã giữ được chiếc bình cuối. Giữ được hàng không chứng minh còn quyền thu. Gia hạn giữ tồn không tự kéo dài thời hạn của quyền thu thanh toán.

Đặc tả phải nói rõ tên đối tượng, không ghi “giữ thành công” rồi để từng bộ phận tự hiểu.

## 3. Bằng chứng nào xác nhận từng sự thật?

### 3.1. Nguồn có thẩm quyền và phạm vi áp dụng

| Bằng chứng | Có thể dùng để xác nhận | Giới hạn cần giữ |
| --- | --- | --- |
| Trang quay về trên trình duyệt | Khách đã quay lại một bước của hành trình | Không tự chứng minh trạng thái nguồn hiện tại |
| Thông báo đã xác minh từ nhà cung cấp | Một sự kiện của đúng tài khoản, phương thức và đối tượng | Cần chống lặp, xét phiên bản và truy vấn khi thiếu tiền đề |
| Kết quả đối chiếu trực tiếp nguồn | Trạng thái, số tiền và phạm vi còn hiệu lực theo nguồn | Phải biết thời điểm và đối tượng được hỏi |
| Ảnh chụp ứng dụng ngân hàng khách | Dữ kiện hỗ trợ khiếu nại hoặc tìm giao dịch | Không đủ để tự cộng tiền hoặc cấp lại quyền thu |
| Nhật ký nội bộ “đã gửi lệnh” | Hệ thống đã phát lệnh theo mã nghiệp vụ | Không đồng nghĩa nguồn đã thực hiện |
| Chứng từ đối soát sau đó | Giúp xác minh khoản thu, hoàn và sai lệch | Không được dùng để âm thầm xóa lịch sử quyết định trước |

Không chỉ kiểm chữ `succeeded`, `approved` hay `authorized`. Cần xác định chữ đó thuộc **đối tượng nào**. Thành công của bước xác thực, của yêu cầu tạo phiên hoặc của quyền thu không thay thế thành công của giao dịch thu.

### 3.2. Hợp đồng bằng chứng tối thiểu

Với một quyền thu, đội phân tích cần làm rõ:

- Quyền thuộc nguồn tiền, tài khoản nhà bán và lần thử nào.
- Tiền tệ, đơn vị lưu tiền, số được chấp thuận và cách hiểu số còn có thể thu.
- Thời điểm bắt đầu, thời điểm hết hiệu lực do nguồn trả về và điều kiện kết thúc sớm.
- Có hỗ trợ thu một phần không, có được thu nhiều lần không, khi nào lần thu là cuối.
- Sau thu một phần, phần chưa dùng còn được giữ hay tự giải tỏa.
- Có thể điều chỉnh/tăng quyền không; có cần khách xác nhận lại và có điều kiện riêng nào.
- Mã nào nhận diện quyền gốc, lệnh thu, giao dịch thu và thông báo để không đếm lặp.

Nếu một khả năng chưa được xác minh, ghi là **chưa có căn cứ để thiết kế nhánh đó**, không mặc định “cổng nào cũng làm được”.

## 4. Bốn số tiền phải đọc riêng trên đơn

### 4.1. Nghĩa vụ, quyền thu, đã thu và đã hoàn

Giả sử đơn có tổng đã chốt `O = 750.000` đồng:

- `O`: nghĩa vụ theo phiên bản đơn được chọn.
- `C`: tổng khoản thu thành công duy nhất được phân bổ cho nghĩa vụ đang xét.
- `F`: tổng khoản hoàn thành công duy nhất thuộc các khoản thu đó.
- `C − F`: thu ròng thực tế theo phạm vi báo cáo này.

Một quyền thu 750.000 đồng khi chưa capture cho kết quả `C = 0`, không phải `C = 750.000`. Sau khi capture 540.000 đồng thành công, `C = 540.000` dù quyền ban đầu là 750.000. Sau hoàn 270.000 đồng thành công, `F = 270.000`.

Không lấy `O − (C − F)` để luôn kết luận khách còn nợ. Nếu hoàn tiền do hủy/trả hợp lệ thì nghĩa vụ tương ứng đã thay đổi; cần phiên bản nghĩa vụ hiện tại hoặc sổ điều chỉnh. Tổng gốc và thu ròng trả lời hai câu hỏi khác nhau.

### 4.2. Sổ theo dõi một quyền thu trong mô hình đơn giản

Để tự đối chiếu bài học, dùng quyền cố định ban đầu `A`, không tăng quyền, không nhiều tiền tệ và không có đính chính từ nguồn:

```text
A = C_A + V_A + E_A + R_A

A   : tổng quyền được chấp thuận ban đầu
C_A : phần quyền đã được dùng bởi các khoản thu thành công
V_A : phần chưa thu đã giải tỏa có xác nhận
E_A : phần chưa thu đã hết hiệu lực có căn cứ
R_A : phần chưa dùng còn hiệu lực, gồm phần đang dành cho lệnh thu chưa rõ
```

Các phần phải không chồng lấn. Nếu một phần đã được ghi giải tỏa thì sự kiện hết hạn đến sau không được cộng thêm cùng phần vào `E_A`. Nếu nguồn có điều chỉnh tăng/giảm quyền hoặc đính chính, mở rộng sổ bằng chứng tương ứng; không ép mọi phương thức vào phương trình đơn giản này.

Với `P_A` là phần trong `R_A` đang dành cho lệnh thu chưa có kết quả cuối cùng, phần có thể đề nghị thu mới theo sổ nội bộ không vượt `R_A − P_A`. Nhưng đây chỉ là giới hạn nội bộ, **không thay kiểm tra quyền còn hiệu lực tại nguồn**.

Cần quy định rõ trường `capturable` của nhà cung cấp đã trừ lệnh đang xử lý hay chưa. Nếu nguồn trả số ròng mà nội bộ lại trừ `P_A` lần nữa, hệ thống có thể chặn thu hợp lệ. Nếu nguồn trả số gộp mà bỏ qua `P_A`, hai nhân viên có thể cùng tiêu một phần quyền.

### 4.3. Hoàn tiền không phục hồi quyền thu cũ

Giả sử `A = 750.000`, đã thu đủ nên `C_A = 750.000`, `R_A = 0`. Khách trả một áo và được hoàn 270.000 đồng. Khi khoản hoàn thành công:

```text
C_A = 750.000      vẫn là lịch sử đã dùng quyền
F   = 270.000      khoản hoàn có nguồn thu riêng
R_A = 0           không tự tăng thành 270.000
```

Nếu khách muốn mua thêm một sản phẩm, đó là nghĩa vụ mua mới hoặc thay đổi có thỏa thuận. Không được lấy số vừa hoàn làm lý do tự capture thêm trên quyền cũ.

## 5. Vòng đời: cho phép thu không phải đã thu

### 5.1. Luồng tham chiếu

```mermaid
flowchart TD
    A["Khách xác nhận phiên bản đơn"] --> B["Yêu cầu cấp quyền thu"]
    B -- "Từ chối hoặc cần thao tác thêm" --> C["Chưa có căn cứ thu; xử lý đúng kết quả nguồn"]
    B -- "Được chấp thuận" --> D["Quyền thu có hiệu lực; đã thu vẫn bằng 0"]
    D -- "Không còn cần dùng" --> E["Giải tỏa phần chưa thu theo nguồn"]
    D -- "Hết hiệu lực có căn cứ" --> F["Kết thúc phần quyền chưa dùng"]
    D -- "Đủ điều kiện sử dụng" --> G["Gửi lệnh thu đúng tiền và phạm vi"]
    G -- "Chưa rõ kết quả" --> H["Giữ phần quyền đang xử lý và danh tính lệnh"]
    H --> M["Đối chiếu lệnh cũ với nguồn có thẩm quyền"]
    G -- "Thất bại cuối" --> I["Không ghi tăng số đã thu"]
    M -- "Xác nhận thất bại cuối" --> I
    I --> N["Đánh giá lại quyền và nghĩa vụ trước khi thử lại"]
    G -- "Thành công có bằng chứng" --> J["Ghi nhận khoản thu duy nhất"]
    M -- "Xác nhận thành công" --> J
    J --> K["Đối soát và chuyển tiền nhà bán ở luồng riêng"]
    J -- "Có nghĩa vụ hoàn hợp lệ" --> L["Hoàn theo khoản thu và dòng hàng"]
```

Khi kết quả lệnh thu chưa rõ, hệ thống không nên diễn giải thành “chưa thu, cứ thử lại bằng mã khác”. Cũng không được giải tỏa phần đang cạnh tranh rồi thông báo chắc chắn đã hết nghĩa vụ tiền. Cần xác minh lệnh cũ có thành công không và áp dụng kết quả một lần.

### 5.2. Trạng thái nên mang nghĩa của đúng đối tượng

| Đối tượng | Nhãn nghiệp vụ minh họa | Câu giải thích cho người vận hành |
| --- | --- | --- |
| Quyền thu | Còn hiệu lực, còn 210.000 có thể dùng | Được phép đề nghị thu phần còn lại theo điều kiện nguồn |
| Lệnh thu | Chờ đối chiếu 210.000 | Chưa được xác nhận thành công hay thất bại cuối |
| Khoản thu | Đã thu 210.000 | Đã có bằng chứng giao dịch thu được áp dụng |
| Giải tỏa | Đã yêu cầu, chưa có kết quả | Không khẳng định hạn mức ngân hàng đã được khôi phục |
| Hoàn | Đang xử lý 270.000 | Nghĩa vụ đã được xử lý đến bước gửi hoàn, chưa phải tiền đã hoàn thành công |
| Chuyển tiền cho nhà bán | Chưa đối soát/chưa chuyển | Không làm mất lịch sử đã thu của khách |

Không dùng một trạng thái `PAID` duy nhất cho cả quyền thu, giao dịch thu và đầu đơn. Nhãn tổng trên đơn cần kèm số đã thu, số còn phải xử lý và phạm vi chính sách.

## 6. Quyết định nhận đơn và giao hàng là một hợp đồng khác

### 6.1. Chọn cửa kiểm soát theo mô hình bán

Một cửa hàng có thể chấp nhận đơn khi còn quyền thu hợp lệ, rồi thu trước khi bàn giao. Cửa hàng khác chỉ nhận cam kết khi đã thu. COD có thể nhận và giao theo một mô hình nợ phải thu được công bố. Không có một cửa chung áp dụng cho mọi đơn.

| Mô hình minh họa | Khi nào được chấp nhận đơn? | Khi nào được bàn giao? | Điều phải đặc tả |
| --- | --- | --- | --- |
| Thu trước khi nhận | Sau khoản thu đúng nghĩa vụ được xác nhận, cùng các điều kiện hàng/ưu đãi | Theo quy tắc thực hiện đơn | Thu muộn khi hàng không còn; hoàn hoặc phục hồi hợp lệ |
| Có quyền thu rồi nhận | Sau khi quyền thu và các điều kiện khác đủ căn cứ | Chỉ khi điều kiện thu trước giao của ca đạt | Quyền hết trước giao; lệnh thu chưa rõ; chuyển nguồn |
| Thu theo từng đợt được hỗ trợ | Theo hợp đồng đã công bố và quyền đủ cho các phần tương ứng | Mỗi đợt cần cửa tiền riêng | Có thật sự được thu nhiều lần; phần nào giữ lại sau lần đầu |
| COD | Theo điều kiện COD, không giả có quyền thu thẻ | Theo quy tắc thu hộ đã chọn | Giao, thu hộ và đối tác chuyển tiền là ba bằng chứng |

Mô hình nào cũng cần một cửa cấp quyền hàng có thẩm quyền. Không để hai khách đều được chấp nhận chiếc cuối chỉ vì cả hai đều có authorization thành công.

### 6.2. Kiểm tra ở thời điểm quyết định, không chỉ lúc mở checkout

Nếu cửa nhận đơn dựa trên quyền thu, đặc tả tối thiểu phải yêu cầu:

1. Đúng phiên bản giá và tổng khách đã xác nhận.
2. Quyền thu thuộc đúng khách/lần thử/nhà bán, đúng tiền tệ và đủ phần cần thiết.
3. Quyền còn hiệu lực khi quyết định sử dụng được chốt theo cơ chế nguồn.
4. Không có quyết định dừng hoặc hoàn đang loại trừ việc tiếp tục cùng lần mua.
5. Giữ tồn, quyền ưu đãi và giới hạn mua còn phù hợp.
6. Kết quả nhận đơn được liên kết với các bằng chứng đã dùng, không chỉ với nhãn mới nhất của màn hình.

Nếu quyền không đủ hoặc hết hạn, không được âm thầm đổi phương thức, tăng số được thu hay dùng lại đồng ý cũ ngoài phạm vi. Nhánh phục hồi phải nêu khi nào cần khách xác nhận lại.

## 7. Giá, ưu đãi và thay đổi phạm vi phải được nối với tiền

### 7.1. Giữ hạn mức không chốt thay toàn bộ điều kiện mua

Giá trị authorization nói nguồn cho phép thu một số tiền, không giải thích số đó được tạo từ dòng hàng nào. Cần giữ phiên bản đơn, số lượng, đơn giá, giảm giá, phí và phân bổ đã chốt.

Nếu giỏ 750.000 được thay bằng giỏ 820.000:

- Không lấy quyền 750.000 để kết luận đã bảo đảm nghĩa vụ 820.000.
- Không mặc định được thu vượt quyền gốc.
- Không tự tăng quyền hoặc lập quyền thứ hai mà không áp dụng quy trình phù hợp và phạm vi khách đã cho phép.
- Kết quả yêu cầu đặt cũ được phát lại theo danh tính cũ; thay giỏ không được biến thành thao tác thu thêm ngầm.

### 7.2. Hủy trước thu, hủy sau thu và hủy khi đang thu

| Thời điểm đã xác minh | Xử lý phần tiền về nguyên tắc | Điều không được làm |
| --- | --- | --- |
| Chỉ có quyền thu, chưa có lệnh thu chưa rõ | Kết thúc/giải tỏa phần không còn cần dùng theo nguồn | Ghi khoản hoàn cho số chưa thu |
| Đã thu thành công phần bị hủy | Xác lập nghĩa vụ hoàn và giao dịch hoàn theo khoản thu | Gọi giải tỏa authorization là đã trả lại số đã thu |
| Một phần đã thu, phần còn lại chưa thu | Tách hoàn phần đã thu và giải tỏa phần chưa thu | Dùng một số “hoàn cả quyền gốc” che hai luồng |
| Lệnh thu đang chưa rõ | Đối chiếu và giữ kiểm soát phần đang xử lý; kết quả tiền đến sau phải được giải quyết | Tạo hoàn hoặc capture mới dựa trên giả định lệnh cũ thất bại |

Hủy cam kết hàng không xóa một khoản thu đã xảy ra. Ngược lại, giải tỏa quyền thanh toán không tự giải phóng giữ tồn hoặc trả lượt mã: mỗi quyền có căn cứ tác động riêng, nhưng các luồng phải được phối hợp để không để sót nghĩa vụ.

### 7.3. Thu một phần có thể làm phần còn lại mất hiệu lực

Khả năng thu nhiều lần không được suy ra từ khả năng thu một phần. Một nhà cung cấp có thể coi lần thu thấp hơn số đã chấp thuận là lần cuối và giải tỏa phần còn lại. Hệ thống phải biết rõ:

- Lần thu đang yêu cầu là cuối hay chưa cuối.
- Cấu hình thực tế có cho giữ phần còn lại để thu sau không.
- Kết quả nguồn nói còn bao nhiêu và còn đến khi nào.

Nếu không hỗ trợ thu nhiều đợt, phải chọn thiết kế khác đã được phê duyệt: gộp mốc thu phù hợp hợp đồng, tạo các phần thanh toán được khách xác nhận, hoặc quy trình khác có căn cứ. Không “cố thu lại phần dư” trên một quyền đã kết thúc.

## 8. Ví dụ hoàn chỉnh: giữ 750.000 nhưng thu theo hai lần giao

### 8.1. Dữ kiện và chính sách giả định

Đơn `O-2405` được khách xác nhận:

| Dòng | Số lượng | Đơn giá | Thành tiền trước giảm | Giảm đã phân bổ | Tiền hàng thực trả |
| --- | --- | --- | --- | --- | --- |
| L1: áo | 2 | 300.000 | 600.000 | 60.000 | 540.000 |
| L2: bình | 1 | 200.000 | 200.000 | 20.000 | 180.000 |
| Tổng hàng | 3 | Không cộng đơn giá | 800.000 | 80.000 | 720.000 |
| Phí giao toàn đơn | Không áp dụng | Không áp dụng | 30.000 | 0 | 30.000 |
| Tổng khách xác nhận | Không áp dụng | Không áp dụng | Không áp dụng | Không áp dụng | 750.000 |

Mỗi áo thực trả 270.000 đồng. Giá và phân bổ không bị tính lại khi chia kiện. Phí 30.000 đồng được thu cùng đợt bình, không nhân theo số kiện và không hoàn trong ca trả áo.

Các giả định bắt buộc của ca:

- Phương thức/cấu hình đã được xác minh **hỗ trợ hai lần capture** và giữ phần còn lại sau lần đầu không cuối.
- Quyền `AUTH-5` được chấp thuận 750.000 đồng, đủ thời hạn cho kế hoạch giao; thời hạn thật vẫn được kiểm tra trước từng lần sử dụng.
- Đơn có thể được chấp nhận khi hàng/ưu đãi đã bảo đảm và `AUTH-5` hợp lệ. Chỉ bàn giao từng kiện sau khi khoản thu tương ứng thành công.
- `S1` giao hai áo; `S2` giao bình. Mỗi đợt có một phạm vi thu không trùng.
- Không có tăng quyền, thuế phát sinh, nguồn tiền thứ hai hoặc đính chính trong ca chính.
- Sau khi nhận đủ, khách trả một áo đủ điều kiện, hoàn theo tiền thực trả gốc. Hàng nhận lại còn cần kiểm tra chất lượng riêng.

### 8.2. Nhật ký tiền và quyền thu

| Mốc | Bằng chứng mới | Quyền còn hiệu lực R | Phần đang thu P | Đã thu lũy kế C | Đã hoàn F | Cách hiểu |
| --- | --- | --- | --- | --- | --- | --- |
| T0 | Khách xác nhận phiên bản v1 | 0 | 0 | 0 | 0 | Có nghĩa vụ mua, chưa có quyền thu |
| T1 | AUTH-5 được chấp thuận 750.000 | 750.000 | 0 | 0 | 0 | Có quyền thu, chưa thu tiền |
| T2 | Gửi CAP-51 cho S1: 540.000 | 750.000 | 540.000 | 0 | 0 | Chưa được bàn giao theo chính sách ca |
| T3 | CAP-51 thành công, chưa phải lần cuối | 210.000 | 0 | 540.000 | 0 | Được bàn giao S1, không cộng lại authorization |
| T4 | Gửi CAP-52 cho S2: 210.000 | 210.000 | 210.000 | 540.000 | 0 | Chờ kết quả, không thu tiếp một CAP mới |
| T5 | CAP-52 thành công, lần cuối | 0 | 0 | 750.000 | 0 | Được bàn giao S2; quyền đã dùng hết |
| T6 | Duyệt trả một áo; RF-51 đang xử lý 270.000 | 0 | 0 | 750.000 | 0 | Có nghĩa vụ hoàn, chưa cộng vào hoàn thành công |
| T7 | RF-51 thành công, trỏ CAP-51 và L1 một áo | 0 | 0 | 750.000 | 270.000 | Thu ròng 480.000; không phục hồi quyền thu |

Ở T2 và T4, `R` theo quy ước bảng vẫn gồm phần đang dành cho lệnh thu. Vì thế `P` không được cộng thêm vào vế bảo toàn. Khi tích hợp với nguồn trả số còn có thể thu đã trừ lệnh đang chạy, phải chuyển đổi rõ về cùng nghĩa trước khi đối chiếu.

Khi nhận lại thông báo CAP-51 hoặc CAP-52, tổng đã thu không thay đổi. Khi nhận lại thành công của RF-51, tổng hoàn vẫn 270.000. Mã thông báo và mã giao dịch là hai lớp nhận diện, không được dùng số thông báo làm số khoản tiền.

### 8.3. Đối chiếu cuối theo dòng và nguồn

```text
Tiền hàng đã chốt = 540.000 + 180.000 = 720.000
Tổng phải trả gốc = 720.000 + 30.000 = 750.000
Đã thu            = CAP-51 540.000 + CAP-52 210.000 = 750.000
Đã hoàn           = RF-51 270.000
Thu ròng          = 750.000 - 270.000 = 480.000

Phần khách giữ    = 1 áo 270.000 + 1 bình 180.000 = 450.000
Cộng phí không hoàn = 450.000 + 30.000 = 480.000
```

RF-51 có nguồn CAP-51, không phải “hoàn trên authorization chưa dùng”. Quyền hoàn của áo dựa trên dòng, số lượng và chính sách trả; không lấy dư địa thu của AUTH-5 để tính. Khoản hoàn đang xử lý phải giữ quyền hoàn tương ứng, không cho một nhân viên khác hoàn cùng chiếc áo bằng mã mới.

### 8.4. Bản bàn giao đủ để kiểm thử

| Thành phần | Kết quả cần lưu/hiển thị |
| --- | --- |
| Phiên bản cam kết | O-2405/v1, tổng 750.000, phân bổ 270.000/áo |
| Quyền thu | AUTH-5, 750.000, thời hạn theo nguồn, hỗ trợ hai lần thu trong ca |
| Phạm vi CAP-51 | Hai áo L1, 540.000, chưa cuối; thành công chỉ một lần |
| Phạm vi CAP-52 | Bình L2 180.000 và phí 30.000; 210.000, cuối |
| Cửa bàn giao | S1 sau CAP-51 thành công; S2 sau CAP-52 thành công |
| Phạm vi hoàn | Một áo L1; RF-51 270.000 từ CAP-51; không hoàn phí |
| Kết quả cuối | Đã thu 750.000, hoàn 270.000, ròng 480.000, quyền thu còn 0 |
| Kho hàng trả | Ghi nhận và phân loại riêng; hoàn thành công không tự tăng tồn bán |

Bốn lựa chọn thiết kế quan trọng:

1. **Lưu quyền thu tách khoản thu:** T1 chưa làm đơn “đã thu đủ”; nếu không tách, T3 có thể bị cộng 750.000 + 540.000 giả.
2. **Gắn lần thu với phạm vi thực hiện:** giúp biết áo đã được thu còn bình chưa; không dùng tổng đúng để che việc thu lặp cùng kiện.
3. **Giữ phân bổ ưu đãi gốc:** một áo hoàn 270.000, không 300.000 và không tính lại ưu đãi theo giá hiện tại.
4. **Tách hoàn khỏi phần chưa capture:** RF-51 giảm thu ròng nhưng không mở lại quyền thu, không biến thành tiền cửa hàng được phép thu tiếp.

### 8.5. Hai nhánh khác của chính đơn, không cộng vào ca chính

**Nhánh A: hủy toàn đơn sau T1, trước mọi lệnh thu.** Cửa hàng xác minh chưa có capture chưa rõ, hủy đúng cam kết, giải tỏa AUTH-5 theo nguồn và giải phóng quyền hàng/ưu đãi đúng phạm vi. Đã thu bằng 0, hoàn tiền bằng 0. Có thể báo “đã gửi yêu cầu giải tỏa”, rồi cập nhật kết quả; không hứa hạn mức trên ứng dụng ngân hàng sẽ hiện lại ngay.

**Nhánh B: sau T3, bình bị hủy trước CAP-52.** Giả định ca cho phép hủy phần bình và không còn thu phí 30.000; nghĩa vụ điều chỉnh còn 540.000. Giải tỏa phần chưa thu 210.000 của AUTH-5, không tạo refund 210.000. Nếu nguồn xác nhận release thành công thì `750.000 = đã thu 540.000 + đã giải tỏa 210.000`. Nhánh này chưa có trả áo; đừng lấy RF-51 của ca chính cộng sang.

Nếu CAP-52 đã được gửi mà chưa rõ kết quả, nhánh B chưa được coi là chỉ giải tỏa 210.000. Phải xử lý kết quả capture: nếu thành công sau quyết định hủy thì ghi nhận khoản đã thu và nghĩa vụ hoàn phù hợp, không xóa tiền thật bằng nhãn “đã hủy”.

## 9. Những tình huống làm lộ thiết kế sai

### 9.1. Quyền thu hết hạn nhưng tồn vẫn đang giữ

Hết quyền thu không mặc nhiên hủy đơn nếu mô hình đã chấp nhận cam kết khác. Hệ thống cần xác định có được xin quyền mới, đổi phương thức theo đồng ý của khách, giữ hàng thêm hay dừng theo chính sách. Trong thời gian đó, không báo còn bảo đảm thanh toán chỉ vì giữ tồn chưa hết.

Nếu nguồn xác nhận quyền hết, không cố dùng thời điểm khách đã bấm xác nhận trước đó để thu trên quyền không còn hợp lệ. Nếu nguồn gián đoạn, ghi “chưa xác minh” thay cho “đã hết” hoặc “chắc còn”.

### 9.2. Khách bị giữ hạn mức hai lần

Một lần mua bị mở hai lần thử và tạo AUTH-A, AUTH-B. Dù chưa capture, khách có thể bị giảm khả năng chi tiêu hai lần. Hệ thống phải nhận diện đây không phải hai nghĩa vụ mua, xác định quyền nào được sử dụng, đối chiếu lệnh thu đang chạy trước khi kết thúc quyền thừa.

Không âm thầm capture cả hai rồi coi refund một khoản sau đó là một thiết kế chống trùng đạt. Mục tiêu là không tạo quyền/lệnh thừa trong phạm vi kiểm soát, và có quy trình xử lý bằng chứng nếu ngoại lệ đã xảy ra.

### 9.3. Capture gửi đi rồi mất phản hồi

Giữ mã nghiệp vụ của CAP-X và phần quyền đã dành cho CAP-X. Truy lại CAP-X hoặc đối chiếu nguồn theo hợp đồng. Nếu cần phát lại, dùng cơ chế nhận diện cũ theo phạm vi cho phép; không tự tạo CAP-Y độc lập cho cùng nghĩa vụ chỉ vì chờ lâu.

Thông báo thành công đến sau phải cộng đúng một giao dịch. Thông báo thất bại cũ của lần thử khác không được xóa một khoản thu thành công có bằng chứng.

### 9.4. Hủy phần chưa thu cạnh tranh với capture

Cần một quyết định có hiệu lực cho cùng phạm vi. Nếu capture đã thành công trước khi hủy được chốt, nghĩa vụ tiền đi theo nhánh đã thu. Nếu hủy đã chốt nhưng capture không thể chặn và vẫn thành công, ghi ngoại lệ và xử lý nghĩa vụ hoàn; không sửa lịch sử thành “chưa thu”.

Một thời điểm trên điện thoại không đủ để phán quyết. Cần bằng chứng tại nguồn, trạng thái xử lý nội bộ và quan hệ giữa quyết định hủy với tác động tiền.

### 9.5. Thu xong nhưng tiền chưa chuyển về cửa hàng

Đây là khác biệt giữa khoản thu của khách, số dư tại trung gian, đối soát và chuyển tiền cho nhà bán. Không đưa đơn từ “đã thu” về “chưa thu” chỉ vì chưa có đợt chuyển ngân hàng. Nếu có đính chính, tranh chấp hoặc thất bại thanh toán thực sự theo phương thức, phải mở sự kiện và quy tắc riêng, không suy từ tiến độ payout.

### 9.6. Giữ được tiền nhưng thua chiếc hàng cuối

Authorization không cấp thêm tồn. Khi yêu cầu không được chấp nhận do thua quyền hàng, xử lý phần thanh toán theo sự thật: giải tỏa phần chưa thu, hoặc xử lý tiền đã thu nếu capture đã xảy ra. Không tước quyền giữ hợp lệ của khách khác để hợp thức hóa một authorization tới trước.

## 10. Mẫu thông tin nghiệp vụ để đội sản phẩm dùng được

### 10.1. Các quan hệ cần truy được

```text
O-2405 / phiên bản nghĩa vụ v1
  -> lần thử PAY-5
     -> quyền AUTH-5
        -> lệnh CAP-51 -> giao dịch thu TX-C51 -> phần L1/S1
        -> lệnh CAP-52 -> giao dịch thu TX-C52 -> phần L2/phí/S2
     -> RF-51 -> TX-C51 -> quyết định trả một áo L1
```

Một mẫu bản chiếu sau khi ca chính hoàn tất, dùng đơn vị đồng:

```json
{
  "order_id": "O-2405",
  "pricing_version": "v1",
  "currency": "VND",
  "original_amount_due": 750000,
  "authorization": {
    "id": "AUTH-5",
    "approved_amount": 750000,
    "lifetime_captured_amount": 750000,
    "remaining_active_amount": 0,
    "pending_capture_allocation": 0,
    "completion_reason": "fully_used"
  },
  "captures": [
    {"id": "TX-C51", "request_id": "CAP-51", "amount": 540000, "scope": "L1:2;S1", "status": "succeeded"},
    {"id": "TX-C52", "request_id": "CAP-52", "amount": 210000, "scope": "L2:1;shipping:30000;S2", "status": "succeeded"}
  ],
  "refunds": [
    {"id": "RF-51", "source_capture_id": "TX-C51", "amount": 270000, "scope": "L1:1", "status": "succeeded"}
  ],
  "captured_total": 750000,
  "refunded_total": 270000,
  "net_collected": 480000
}
```

Đây là sản phẩm mô tả quan hệ nghiệp vụ, không phải schema tích hợp của một nhà cung cấp. Bản ghi thực tế còn cần nguồn có thẩm quyền, mốc hiệu lực, phiên bản, quyền thao tác và liên kết chứng từ. Không đưa số thẻ đầy đủ, dữ liệu xác thực hay bí mật thanh toán vào bản đặc tả, nhật ký hoặc thông báo hỗ trợ.

### 10.2. Màn hình phải giúp ra quyết định đúng

Màn hình vận hành nên tách ít nhất:

- Tổng khách đã xác nhận và phiên bản nghĩa vụ hiện tại.
- Quyền thu có hiệu lực, phần còn dùng được, phần đang xử lý và hạn tại nguồn.
- Các khoản thu theo trạng thái cuối và các lệnh chưa rõ.
- Phần đã giải tỏa/hết quyền, không gộp vào hoàn.
- Nghĩa vụ hoàn, hoàn đang xử lý và hoàn thành công.
- Cửa cho phép bàn giao cùng lý do chưa đạt theo từng kiện.

Nút “Thu tiền” cần quyền thao tác và kiểm soát ngay lúc chốt; nút bị mờ trên trình duyệt không đủ chống hai nhân viên cùng gửi. Nút “Hủy đơn” phải cho thấy phần tiền nào cần giải tỏa, phần nào cần hoàn và phần nào đang chờ đối chiếu.

## 11. Tiêu chí nghiệm thu theo tác động, không chỉ theo nhãn

| Mã | Cho trước | Khi | Thì |
| --- | --- | --- | --- |
| AC-01 | Đơn 750.000 chỉ có quyền thu hợp lệ | Mở tổng tiền đơn | Đã thu là 0; hiển thị quyền thu riêng 750.000 |
| AC-02 | AUTH-5 và CAP-51 thành công 540.000 | Tổng hợp tiền | Đã thu là 540.000, không cộng authorization vào |
| AC-03 | Lệnh thu 210.000 chưa rõ | Người thứ hai đề nghị cùng phần tiền | Không tạo capture độc lập dùng trùng phần quyền |
| AC-04 | TX-C51 đã được áp dụng | Nhận thông báo mới cho cùng giao dịch | Tổng đã thu không tăng lần hai |
| AC-05 | Chỉ có quyền chưa thu, không còn lệnh chưa rõ | Hủy toàn bộ theo chính sách | Tạo luồng kết thúc quyền chưa dùng, không ghi refund cho số chưa thu |
| AC-06 | Đã thu 540.000, còn quyền 210.000 | Hủy phần còn lại theo nhánh B | Tách nghĩa vụ điều chỉnh và giải tỏa 210.000; không báo hoàn 210.000 |
| AC-07 | Đã thu đủ và duyệt trả một áo | Hoàn thành công 270.000 | Thu ròng 480.000; quyền thu cũ không tăng |
| AC-08 | Quyền đã hết hiệu lực tại nguồn | Có đề nghị thu từ dữ liệu cũ | Không chấp nhận thu dựa trên ảnh chụp cũ; có kết quả phục hồi hoặc dừng rõ |
| AC-09 | Quyền hàng và quyền tiền có hạn khác nhau | Giữ tồn được gia hạn | Không tự sửa hạn của authorization |
| AC-10 | Nhà cung cấp chỉ cho một lần thu cuối | Thu một phần đã kết thúc quyền | Không cho thu tiếp trên phần mà nguồn đã giải tỏa |
| AC-11 | Lần mua có hai quyền thu ngoài ý muốn | Đối chiếu kết quả | Không nhân nghĩa vụ; xác định quyền dùng/thừa và xử lý phần đang chạy trước khi kết thúc |
| AC-12 | Capture thành công nhưng payout chưa diễn ra | Mở đơn và báo cáo | Không đưa số đã thu về 0 chỉ vì chưa chuyển tiền cho nhà bán |
| AC-13 | Hủy cạnh tranh với capture chưa rõ | Kết quả nguồn đến sau | Ghi đúng khoản thu thật, giải quyết nghĩa vụ hoàn nếu cần, không ghi xóa lịch sử |
| AC-14 | Cả hai khách có authorization, chỉ còn một bình | Cửa quyền hàng phân xử | Tổng quyền hàng hợp lệ không vượt nguồn; người thua có nhánh tiền riêng |
| AC-15 | Cùng khóa đặt hàng nhưng giỏ đã đổi | Gửi lại | Không âm thầm thay tổng thu hoặc quyền gốc; trả xung đột/luồng xác nhận mới theo hợp đồng |
| AC-16 | RF-51 đang xử lý và thông báo thu/hoàn lặp | Nhân viên kiểm tiền | Không nhân khoản thu/hoàn hoặc cho hoàn vượt quyền; đối chiếu từng giao dịch nguồn |

Bộ dữ liệu kiểm thử phải cho phép tính lại số tiền, không chỉ chụp một màn hình `authorized` hoặc `paid`. Khi nguồn không cung cấp đủ bằng chứng để kết luận, kết quả nghiệm thu đúng có thể là trạng thái chờ đối chiếu cùng hành động được phép, không phải ép thành công/thất bại để đóng hồ sơ.

## 12. Lỗi thường gặp và cách sửa

| Cách làm sai | Hệ quả nghiệp vụ | Cách sửa cụ thể |
| --- | --- | --- |
| Thấy ngân hàng giảm số có thể dùng là ghi đã thu | Báo sai tiền và mở cửa giao sai | Đọc loại bằng chứng; tách quyền thu khỏi giao dịch thu |
| Cộng số được authorize và số capture | Số đã thu vượt thực tế dù mỗi chứng từ đúng | Chỉ cộng khoản thu thành công duy nhất; quyền là một sổ khác |
| Gọi giải tỏa quyền là hoàn tiền | Khách được báo đã nhận lại tiền dù chưa có khoản thu | Ghi hành động đúng đối tượng và trạng thái kết quả nguồn |
| Mọi authorization đều có một thời hạn cố định | Quyền hết sớm hoặc bị dùng sau hạn thật | Lưu hạn do nguồn cung cấp và điều kiện phương thức/cấu hình |
| Có partial capture là mặc định multicapture | Lần đầu kết thúc quyền, đợt sau không thu được | Xác minh khả năng nhiều đợt và ý nghĩa lần cuối trước thiết kế |
| Lệnh thu timeout thì tạo mã mới | Hai khoản thu thật cho một nghĩa vụ | Giữ danh tính lệnh cũ, dành phần tiền đang xử lý và đối chiếu |
| Hoàn tiền làm tăng lại số còn có thể capture | Thu lại một phần đã trả khách không có căn cứ | Bảo toàn lịch sử dùng quyền; hoàn là luồng riêng theo khoản thu |
| Chỉ ẩn nút thu sau lần bấm đầu | Hai màn hình vẫn tiêu cùng phần quyền | Kiểm soát tại cửa quyết định, xác minh số còn dùng được và phạm vi |
| Authorization đủ tiền là nhận chiếc cuối | Hai đơn tranh cùng nguồn đều có lời hứa | Phân xử quyền hàng độc lập, phối hợp dừng/giải tỏa/hoàn đúng bằng chứng |
| Chưa có payout nên gọi khách trả lần nữa | Khách bị thu hai lần, báo cáo không đối chiếu được | Tách thu khách, đối soát và chuyển tiền nhà bán |
| Dùng giá hiện tại để tính hoàn áo đã thu | Hoàn sai quyền lợi và mất dấu phân bổ | Dùng dòng, số lượng và phân bổ đã chốt của đơn gốc |
| Hủy đơn là đóng hết trạng thái tiền | Capture/hoàn muộn bị bỏ sót hoặc che đi | Giữ nghĩa vụ tiền và ngoại lệ mở đến khi có kết quả cuối phù hợp |

## 13. Bài thực hành

Bốn bài dưới đây dùng dữ kiện riêng, không cộng vào O-2405 và không nối tiếp nhau. Mọi giá trị là đồng; không có thuế/phí khác ngoài số đã cho.

### Bài 1. Một dòng sao kê tạm và một màn hình bán hàng

Đơn A có nghĩa vụ 640.000. Nguồn trả quyền thu AUTH-A 640.000 còn hiệu lực; chưa có lệnh capture. Nhân viên nhập `paid_amount = 640000` vì khách gửi ảnh hạn mức giảm 640.000.

Yêu cầu:

1. Xác định số đã thu, số có quyền thu và số thu ròng có căn cứ.
2. Viết lại thông tin trên màn hình để không nhầm hai số.
3. Nếu khách hủy trước mọi lệnh thu và chính sách cho phép, cần luồng tiền nào? Có được ghi refund 640.000 không?
4. Viết một tiêu chí ngăn giao hàng nếu cửa giao của ca yêu cầu đã thu thành công.

<details>
<summary>Tự đối chiếu bài 1</summary>

1. Đã thu 0, quyền thu 640.000, thu ròng 0. Ảnh ứng dụng không thay thế giao dịch capture.
2. Có thể hiển thị “Được phép thu 640.000; đã thu 0; còn chờ thu”, kèm hạn nguồn và cửa giao. Không gán `paid_amount` bằng authorization.
3. Xác minh không có lệnh thu chưa rõ rồi kết thúc/giải tỏa quyền chưa dùng theo nguồn. Không có khoản thu để hoàn, nên refund bằng 0. Kết quả giải tỏa và thời điểm ngân hàng khôi phục hiển thị cần được phân biệt.
4. Cho trước chỉ AUTH-A thành công và chưa capture, khi yêu cầu bàn giao, thì không cho bàn giao theo cửa “thu trước giao”, đồng thời nêu rõ thiếu bằng chứng khoản thu, không gọi là thiếu authorization.

</details>

### Bài 2. Thu một phần rồi hủy phần chưa thu

Quyền AUTH-B là 900.000, cho phép nhiều capture và đã xác minh còn hiệu lực. CAP-B1 thu thành công 600.000 cho kiện đã giao. Chưa có lệnh thu khác. Khách hủy phần chưa giao 300.000; chính sách giảm nghĩa vụ đúng 300.000, không thu hồi ưu đãi hay phí. Nguồn xác nhận giải tỏa 300.000.

Yêu cầu: lập bốn số đã thu, đã giải tỏa chưa thu, đã hoàn, thu ròng; viết phương trình quyền AUTH-B và giải thích vì sao không báo “đã hoàn 300.000”. Nếu sau đó khách trả một món trong kiện đầu có giá thực trả 120.000 và refund thành công, các số nào thay đổi?

<details>
<summary>Tự đối chiếu bài 2</summary>

Sau hủy: đã thu 600.000, đã giải tỏa 300.000, đã hoàn 0, thu ròng 600.000. Quyền còn hiệu lực bằng 0 và `900.000 = 600.000 đã dùng + 300.000 đã giải tỏa`.

Không báo hoàn 300.000 vì số đó chưa từng được thu trong ca. Nghĩa vụ hiện tại giảm còn 600.000, phù hợp số đã thu; không lấy tổng gốc 900.000 để tiếp tục đòi 300.000.

Sau lần trả độc lập tiếp theo: đã thu vẫn 600.000, đã giải tỏa vẫn 300.000, hoàn thành công tăng thành 120.000, thu ròng còn 480.000. Quyền thu không tự mở lại 120.000. Quyền hoàn cần trỏ khoản CAP-B1, món được trả và chính sách đang áp dụng.

</details>

### Bài 3. Lệnh thu chưa rõ không phải số không

AUTH-C là 500.000. CAP-C1 đã thành công 320.000. Còn quyền theo sổ gộp 180.000, trong đó toàn bộ 180.000 đang dành cho CAP-C2 chưa rõ kết quả. Nhân viên đề nghị CAP-C3 180.000 bằng mã mới. Sau đó nguồn xác nhận CAP-C2 thành công và gửi lại thông báo đó hai lần.

Yêu cầu:

1. Tính phần có thể dành cho một lệnh thu mới trước khi biết CAP-C2.
2. Nêu quyết định với CAP-C3 và cách phục hồi CAP-C2.
3. Tính số đã thu cuối cùng, số lệnh capture thành công có ý nghĩa tiền và số còn có thể thu trong ca.
4. Nếu một hệ thống nguồn trả trực tiếp `capturable = 0` ở thời điểm CAP-C2 đang chạy, có trừ 180.000 lần nữa để kết luận số âm không?

<details>
<summary>Tự đối chiếu bài 3</summary>

1. Theo quy ước số gộp của đề: `R − P = 180.000 − 180.000 = 0`.
2. Không tạo CAP-C3 độc lập cho cùng phần nghĩa vụ. Truy hoặc đối chiếu CAP-C2 theo danh tính cũ; phần chưa rõ vẫn phải được kiểm soát, không giải phóng tùy tiện.
3. Đã thu cuối bằng `320.000 + 180.000 = 500.000`; có hai khoản thu thành công tương ứng CAP-C1/CAP-C2, không phải bốn khoản vì hai thông báo lặp. Quyền còn lại 0.
4. Không. Trường nguồn có thể đã là số ròng. Cần ánh xạ nghĩa trường trước khi kết hợp sổ nội bộ; không trừ hai lần cùng phần đang xử lý rồi dùng số âm giả để xử lý nghiệp vụ.

</details>

### Bài 4. Bàn giao một đơn tách giao, thu và trả một phần

Đơn D gồm 3 ly, đơn giá 180.000; một khay 240.000. Giảm cấp đơn 78.000 được phân bổ theo tỷ lệ tiền hàng gốc; phí giao 30.000 không giảm. Một quyền AUTH-D đủ tổng, cấu hình xác minh hỗ trợ hai lần capture. Kiện S-D1 giao 2 ly; S-D2 giao 1 ly và khay. Phí giao được thu cùng S-D2. Thu mỗi kiện trước khi bàn giao; cả hai capture đều thành công. Khách trả 1 ly từ S-D1; chính sách giữ phân bổ gốc, không hoàn phí, refund thành công.

Yêu cầu:

1. Tính phân bổ giảm của ly và khay, tiền thực trả một ly, tổng đơn.
2. Tính hai khoản capture, số hoàn và thu ròng.
3. Lập tối thiểu năm liên kết dữ liệu cần có để giải thích số cuối.
4. Viết ba tiêu chí nghiệm thu: authorization chưa đủ cho cửa giao, capture lặp không tăng tiền, refund không phục hồi quyền thu.
5. Xét nhánh độc lập: sau khi thu S-D1 thì S-D2 bị hủy và phí giao cũng bị bỏ, chưa có lệnh capture S-D2. Cần giải tỏa bao nhiêu và hoàn bao nhiêu ở nhánh này?

<details>
<summary>Tự đối chiếu bài 4</summary>

Tiền hàng gốc: `3 × 180.000 + 240.000 = 780.000`. Giảm 78.000 tương ứng 10% trong dữ kiện ca. Ly nhận giảm tổng 54.000, mỗi ly giảm 18.000 nên thực trả 162.000. Khay giảm 24.000, thực trả 216.000.

```text
Tiền hàng sau giảm = 3 × 162.000 + 216.000 = 702.000
Tổng đơn          = 702.000 + 30.000 = 732.000
CAP-D1            = 2 × 162.000 = 324.000
CAP-D2            = 162.000 + 216.000 + 30.000 = 408.000
Hoàn một ly       = 162.000
Thu ròng          = 732.000 - 162.000 = 570.000
Phần giữ + phí    = 2 × 162.000 + 216.000 + 30.000 = 570.000
```

Liên kết cần có: đơn/phiên giá với phân bổ; AUTH-D với lần thử và hạn nguồn; CAP-D1 với AUTH-D, hai ly và S-D1; CAP-D2 với AUTH-D, ly/khay/phí và S-D2; khoản hoàn với CAP-D1 và một ly được duyệt trả; danh tính thông báo với giao dịch tiền gốc. Giữ quyền xem dữ liệu thanh toán trong phạm vi cần thiết.

Ba tiêu chí mẫu:

- Cho trước AUTH-D được chấp thuận nhưng CAP-D1 chưa thành công, khi xin bàn giao S-D1, thì chưa đạt cửa thu-trước-giao; không cộng 732.000 vào đã thu.
- Cho trước CAP-D1 đã thành công 324.000, khi nhận một thông báo khác cùng giao dịch, thì đã thu vẫn 324.000 ở mốc đó, không tạo khoản thu thứ hai.
- Cho trước đã thu đủ và hoàn một ly 162.000 thành công, khi mở số quyền thu còn lại, thì vẫn 0; thu ròng 570.000 không được dùng làm số “đã dùng authorization” để mở thêm quyền.

Ở nhánh hủy độc lập sau S-D1: nghĩa vụ còn 324.000, giải tỏa phần chưa thu 408.000 nếu nguồn xác nhận. Hoàn bằng 0 vì chưa có trả ly trong nhánh này và phần bị hủy chưa capture. Không cộng refund 162.000 của ca chính sang.

</details>

## 14. Câu hỏi tự kiểm tra

1. Vì sao thành công của bước xác thực khách hoặc tạo phiên thanh toán chưa đủ để ghi tăng số đã thu?
2. Khả năng thu một phần khác khả năng thu nhiều lần như thế nào? Điều gì cần xác minh trước khi hứa giao hai đợt trên cùng một authorization?
3. Sau khi gửi yêu cầu giải tỏa, có được hứa ngay rằng số tiền khả dụng trong ứng dụng ngân hàng đã trở lại không? Vì sao?
4. Vì sao một đơn đã capture thành công không trở thành chưa thu chỉ vì tiền chưa chuyển về tài khoản ngân hàng của nhà bán?
5. Vì sao tổng đơn gốc trừ thu ròng có thể cho ra một số dương nhưng không có nghĩa khách còn nợ số đó sau trả hàng hợp lệ?
6. Khi giữ tồn được gia hạn nhưng authorization không được gia hạn tại nguồn, cửa bàn giao cần xem lại điều gì thay vì sao chép thời hạn giữ tồn sang quyền thu?

<details>
<summary>Đáp án gợi ý câu hỏi tự kiểm tra 1–6</summary>

1. Thành công phải được đọc theo đúng đối tượng: xác thực chứng minh một bước cho phép, tạo phiên chứng minh phiên đã được tạo. Chỉ bằng chứng khoản capture đúng nguồn, số tiền, tiền tệ và phạm vi mới được cộng vào số đã thu; không chuyển nghĩa một nhãn thành công giữa các đối tượng.
2. Thu một phần chỉ nói số capture thấp hơn quyền được chấp thuận; phần dư có thể bị giải tỏa ngay nếu đó là lần cuối. Thu nhiều lần cần khả năng và cấu hình thực tế cho phép giữ phần dư sau lần chưa cuối, cùng thời hạn đủ cho từng đợt; không suy khả năng thứ hai từ khả năng thứ nhất.
3. Không. Đã gửi yêu cầu, nguồn xác nhận giải tỏa và ngân hàng cập nhật hiển thị là các mốc khác nhau. Chỉ thông báo mốc đã có bằng chứng và hướng dẫn theo dõi phần còn chờ, tránh hứa khách đã có lại hạn mức chỉ dựa vào nhật ký gửi lệnh.
4. Capture của khách và payout cho nhà bán là hai luồng khác nhau. Tiến độ chuyển tiền không xóa khoản thu đã được xác nhận; nếu có đính chính hoặc tranh chấp thì phải xử lý bằng sự kiện và quy tắc tương ứng, không gọi khách thanh toán lại chỉ vì payout chưa tới.
5. Tổng gốc không phản ánh nghĩa vụ đã giảm do trả hàng. Ví dụ ca O-2405 có tổng gốc 750.000 và thu ròng 480.000 sau hoàn một áo 270.000; phần chênh 270.000 là quyền lợi hoàn hợp lệ, không phải nợ mới. Phải đối chiếu nghĩa vụ hiện tại hoặc sổ điều chỉnh thay vì tự đòi chênh lệch.
6. Cần xác minh quyền thu còn hiệu lực tại nguồn, trạng thái lệnh đang chạy và điều kiện thu-trước-giao của từng kiện. Quyền hàng và quyền tiền độc lập; có thể cần xin quyền mới với phạm vi đồng ý phù hợp hoặc dừng/phục hồi theo chính sách, không tự gia hạn quyền tiền bằng dữ liệu giữ tồn.

</details>

## 15. Checklist nghiệm thu

- [ ] Định nghĩa riêng quyền thu, lệnh thu, giao dịch thu, giải tỏa và hoàn; mỗi trạng thái trỏ đúng đối tượng cùng nguồn bằng chứng.
- [ ] Màn hình chỉ có authorization hiển thị số đã thu bằng 0 và không mở cửa thu-trước-giao bằng nhãn thành công chung.
- [ ] Ghi rõ tiền tệ, đơn vị lưu tiền, thời hạn theo nguồn và ý nghĩa số còn có thể thu; không dùng một hạn cố định cho mọi phương thức.
- [ ] Kiểm chứng khả năng partial capture và multicapture riêng; lần cuối phải kết thúc phần quyền dư đúng kết quả nguồn.
- [ ] Tính được phương trình quyền thu không chồng lấn và quy định số nguồn là gộp hay đã trừ phần đang xử lý để không trừ hai lần.
- [ ] Gắn mỗi capture với phiên bản nghĩa vụ, dòng hàng, số lượng, phí và kiện tương ứng; không thu lại cùng phạm vi bằng mã khác.
- [ ] Phát lại yêu cầu đặt hàng và thông báo tiền không nhân số đơn, quyền hàng hoặc khoản thu; thay giỏ phải vào nhánh xung đột/xác nhận mới đúng hợp đồng.
- [ ] Lệnh capture chưa rõ giữ danh tính và phần tiền đang xử lý; có bước đối chiếu trước khi gửi mới, giải tỏa hoặc kết luận chưa thu.
- [ ] Kiểm thử hủy trước thu, sau thu và cạnh tranh với thu; tách giải tỏa phần chưa thu khỏi nghĩa vụ hoàn phần đã thu.
- [ ] Tính hoàn một phần từ số lượng, phân bổ gốc và nguồn capture; hoàn đang xử lý không cho hoàn trùng và hoàn thành công không phục hồi authorization.
- [ ] Kiểm thử hai người mua chiếc cuối: quyền hàng không vượt tồn có thẩm quyền và người thua có nhánh giải tỏa/hoàn phù hợp sự thật thanh toán.
- [ ] Cửa bàn giao kiểm điều kiện tiền và quyền hàng tại thời điểm quyết định; payout, hoàn tiền và nhập lại hàng trả không được tự thay thế các bằng chứng này.

## 16. Bản bàn giao cuối: nói rõ “được phép”, “đang làm” và “đã xảy ra”

Một đặc tả tốt không dừng ở đổi tên trạng thái. Nó giúp người đọc trả lời được:

- Khách đã xác nhận nghĩa vụ nào, theo phiên bản giá và phân bổ nào?
- Nguồn đang cho phép thu phần nào, trong bao lâu, với khả năng thu một hay nhiều lần đã xác minh?
- Lệnh nào đang dùng phần quyền đó và kết quả nào còn chưa rõ?
- Tiền nào đã thu thật theo bằng chứng, không đếm theo số thông báo?
- Phần chưa thu cần giải tỏa hay phần đã thu cần hoàn khi cam kết thay đổi?
- Quyền hàng, quyền mã và cửa bàn giao bị ảnh hưởng thế nào, có điều gì vẫn đang mở?

Với O-2405, bản tóm tắt có thể viết: “Nguồn cấp quyền thu 750.000 nhưng lúc đó đã thu bằng 0. Hai lần thu được hỗ trợ lần lượt xác nhận 540.000 cho hai áo và 210.000 cho bình cùng phí. Hoàn một áo 270.000 theo phân bổ gốc làm thu ròng còn 480.000; không mở lại quyền thu, không tự đưa hàng trả vào tồn bán”.

Tách đúng ba lớp **quyền được phép**, **lệnh đang xử lý** và **giao dịch đã xảy ra** là cách tránh vừa báo sai tiền cho khách, vừa làm sai cửa nhận đơn, giao hàng và hoàn một phần.

## Tài liệu tham khảo

- [Stripe — Place a hold on a payment method](https://docs.stripe.com/payments/place-a-hold-on-a-payment-method): ví dụ chính thức về tách authorization/capture, thời hạn và giới hạn hỗ trợ. Khả năng cụ thể phải được kiểm tra theo phương thức và cấu hình thực tế.
- [Stripe — Refund and cancel payments](https://docs.stripe.com/refunds): đối chiếu hủy khoản chưa capture với hoàn khoản đã thành công. Chính sách chia hàng, phân bổ giảm và hoàn phí trong bài là giả định riêng của ca học tập.

- [Stripe — Capture a payment multiple times](https://docs.stripe.com/payments/multicapture): tra cứu điều kiện hỗ trợ nhiều lần capture, ý nghĩa lần thu chưa cuối/cuối và cách giải tỏa phần dư; dùng để kiểm chứng giả định thu theo hai kiện, không mặc định mọi tài khoản hoặc phương thức đều hỗ trợ.
