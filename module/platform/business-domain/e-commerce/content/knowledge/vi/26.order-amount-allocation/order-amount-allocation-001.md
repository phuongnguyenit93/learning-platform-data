# Phân bổ giảm giá toàn đơn xuống từng dòng theo chính sách đã chọn

> **Trọng tâm bài học:** Phân bổ một khoản giảm toàn đơn đã hợp lệ xuống đúng dòng và từng phần lượng để giải thích giá phải trả, giá hủy và giá hoàn. **Nguyên tắc cốt lõi:** Tổng phải được bảo toàn theo chính sách và phiên đã chấp nhận; một đồng phần dư hoặc một yêu cầu gửi lại không được làm đổi quyền tiền của khách.

## Mục tiêu học tập

- Phân biệt điều kiện được giảm, cơ sở chia giảm, giá thực trả và tiền thật đã thu.
- Tính giảm theo tỷ trọng trên đúng phạm vi, thứ tự ưu đãi và quy tắc xử lý phần dư.
- Phân bổ đến từng đơn vị hoặc phần lượng để xử lý hủy/trả nhiều lần không lệch tổng.
- Thiết kế điểm chốt giá và kết quả khi sửa giỏ, gửi lại yêu cầu hoặc có cạnh tranh sản phẩm cuối.
- Viết tiêu chí nghiệm thu đối chiếu giá từng dòng, tổng đơn và quyền hoàn theo chính sách đã chọn.

## 1. Giảm ở đầu đơn nhưng quyền lợi phát sinh ở từng dòng

Một đơn hàng được giảm 100.000 đồng không có nghĩa mọi sản phẩm đều được giảm cùng số tiền, cũng không có nghĩa nhà bán có thể tùy ý chọn một dòng để trừ hết. Khách có thể hủy một trong hai sản phẩm cùng loại, chỉ trả một phần đơn hoặc giữ lại món không tham gia chương trình. Khi đó, tổng giảm ở đầu đơn phải giải thích được bằng phần giảm của từng dòng và từng đơn vị hàng.

Phân bổ là việc gắn **một khoản giảm đã được xác định hợp lệ** với các dòng thuộc phạm vi hưởng, theo một chính sách có thể lặp lại và đối chiếu. Phân bổ không tự quyết định khách có đủ điều kiện dùng mã hay không; cũng không tự thay thế chính sách hủy, trả, hoàn hoặc thu hồi ưu đãi. Các quyết định này liên quan nhưng cần giữ ranh giới rõ ràng.

Ví dụ, mã ghi “giảm 100.000 cho đơn từ 800.000” còn để ngỏ nhiều câu hỏi: 800.000 tính trước hay sau giảm riêng sản phẩm; có tính phí giao và quà tặng không; sản phẩm bị loại có góp vào ngưỡng không; 100.000 chia theo giá niêm yết hay giá còn lại; sau hủy một món có xét lại điều kiện không? Nếu chưa chốt những điểm đó, một bảng chia tiền đúng phép tính vẫn có thể sai cam kết với khách.

Đầu ra cần đạt là một ảnh chụp nhất quán: khách phải trả bao nhiêu cho từng phần, mỗi chương trình góp bao nhiêu, số giảm lẻ được xử lý thế nào và khi thay đổi số lượng thì dùng căn cứ nào. Bài này chỉ tập trung vào phân tích nghiệp vụ thương mại điện tử, không lặp lại kỹ thuật khảo sát yêu cầu hoặc ký pháp BA cơ bản.

## 2. Tách xác định ưu đãi, phân bổ và thu tiền

### 2.1. Các đại lượng không nên dùng thay nhau

| Đại lượng | Ý nghĩa trong bài | Không được hiểu thành |
|---|---|---|
| Giá hàng trước giảm | Giá của lượng hàng được khách xác nhận ở phiên đơn cụ thể | Giá đang hiển thị tại thời điểm xử lý hoàn |
| Giảm riêng dòng | Khoản giảm đã gắn trực tiếp với sản phẩm hoặc dòng trước khi phân bổ khoản toàn đơn | Một khoản toàn đơn cần chia lại lần nữa |
| Cơ sở phân bổ | Giá trị được chính sách chọn làm trọng số cho các dòng đủ điều kiện | Mọi số tiền khách phải trả, kể cả phí giao |
| Giảm toàn đơn áp dụng thực tế | Số giảm đã qua điều kiện, giới hạn và thứ tự cộng dồn | Mệnh giá trên hình quảng cáo trong mọi trường hợp |
| Giảm phân bổ cho dòng | Phần của một khoản giảm toàn đơn được gắn với dòng đó | Tiền đã trả lại cho khách |
| Giá thực trả của dòng | Giá trị khách chịu cho dòng sau các khoản giảm trong phạm vi bài | Bằng chứng nhà bán đã thu tiền |
| Khoản thu | Tiền thật đã được xác minh, có danh tính và liên kết với nghĩa vụ | Giá trị giảm hoặc giá thực trả trên đơn |
| Quyền hoàn | Giá trị cần trả lại khi có căn cứ hủy/trả và khoản tiền liên quan | Một kết quả tự phát sinh chỉ vì có bảng phân bổ |

Trong bài, số tiền đều tính bằng VND và đơn vị quyết toán nhỏ nhất là một đồng. Giá và các khoản giảm của bộ dữ kiện đã là số được phép sử dụng để tính nghĩa vụ; không cộng thêm thuế ngoài bảng. Nếu quy trình thực tế tính thuế riêng, BA phải chốt vị trí tính thuế và cơ sở của từng bước; không tự suy chính sách thuế từ ví dụ này.

### 2.2. Ba công việc theo đúng thứ tự

1. **Xác định ưu đãi được áp dụng:** kiểm phạm vi, ngưỡng, khả năng cộng dồn và mức giảm thực tế.
2. **Phân bổ mức giảm ấy:** chọn dòng đủ điều kiện, trọng số, quy tắc làm tròn và dấu vết giải thích.
3. **Xác định nghĩa vụ và đối chiếu tiền:** cộng giá ròng từng dòng cùng phí hoặc điều chỉnh riêng; sau đó mới đối chiếu khoản đã thu, còn thiếu hay phải hoàn.

Không phân bổ mệnh giá chưa chắc được áp dụng, rồi dùng kết quả đó để chứng minh khách đủ điều kiện. Cũng không coi đơn có giá thực trả 930.000 là bằng chứng đã nhận 930.000. Đơn chờ thanh toán vẫn có thể có phân bổ hoàn chỉnh nhưng khoản thu bằng 0.

Luồng sau thể hiện hợp đồng kết quả của chính sách phân bổ, không chọn thay công nghệ triển khai:

```mermaid
flowchart TD
    A["Đọc cùng phiên giỏ, chính sách và thứ tự ưu đãi"] --> B["Xác định dòng tham gia và cơ sở sau bước giảm trước"]
    B --> C{"Có cơ sở dương và đủ điều kiện chương trình?"}
    C -->|Không| D["Không áp dụng khoản giảm; không chia cho phí hoặc chia cho không"]
    C -->|Có| E["Chốt mức giảm thực tế D và tổng cơ sở B"]
    E --> F["Tính phần chính xác và phần nguyên của từng dòng"]
    F --> G["Phân phối phần dư theo phần lẻ và mã dòng ổn định"]
    G --> H{"Tổng giảm bằng D và từng dòng trong giới hạn?"}
    H -->|Không| I["Dừng chốt; kiểm lại đầu vào và chính sách"]
    H -->|Có| J["Phân bổ đến đơn vị; đối chiếu giá ròng và phí riêng"]
    D --> J
    J --> K{"Khách chấp nhận đúng phiên và quyền hàng hợp lệ?"}
    K -->|Chưa| L["Giữ báo giá chưa chốt; tính phiên mới khi giỏ đổi"]
    L --> A
    K -->|Rồi| M["Lưu ảnh chụp giá, phân bổ và danh tính yêu cầu"]
    M --> N["Dùng phần lượng gốc cho hủy hoặc trả được chấp nhận"]
    N --> O["Đối chiếu khoản thu, lần hoàn và quyền còn lại riêng"]
```

Gửi lại cùng yêu cầu đã chấp nhận phải đọc kết quả ở M, không chạy thêm một lượt giảm từ E. Nếu giỏ thay đổi trước chốt thì đánh giá phiên mới từ A; còn sau chốt, N dùng chính sách điều chỉnh và giá phần lượng đã lưu. O không suy số đã hoàn từ số giảm giá, cũng không cho phép giao lượng đã hủy chỉ vì đơn đủ tiền.

## 3. Chốt hợp đồng chính sách trước khi chia tiền

Một chính sách đủ dùng cần trả lời được các quyết định dưới đây. Hai doanh nghiệp có thể chọn khác nhau; điều cần nghiệm thu là tính nhất quán với chính sách đã công bố và được chấp nhận, không phải ép mọi bên theo một công thức duy nhất.

| Quyết định | Cần chốt cụ thể | Sai lệch nếu để ngầm |
|---|---|---|
| Phạm vi dòng | Loại hàng, người bán, danh mục, số lượng và phần bị loại | Món không tham gia vẫn bị giảm hoặc được hoàn sai |
| Cơ sở kiểm ngưỡng | Trước/sau giảm riêng; có tính phí hay phần bị loại không | Cùng giỏ nhưng bên bán và khách tính đủ điều kiện khác nhau |
| Cơ sở phân bổ | Giá niêm yết, giá sau giảm riêng, số lượng hoặc quy tắc khác | Tổng giảm đúng nhưng quyền từng dòng khác cam kết |
| Mức giảm thực tế | Cố định, tỷ lệ, trần, số tối đa theo cơ sở hợp lệ | Phân bổ vượt tiền hàng hoặc trừ hai lần mức trần |
| Thứ tự ưu đãi | Chương trình nào trước, chương trình nào sau; có được cộng dồn không | Giá còn lại và phạm vi của chương trình sau bị tính sai |
| Độ chính xác | Đồng tiền, đơn vị nhỏ nhất, cách xử lý phần dư | Thiếu/thừa một vài đồng khi cộng dòng hoặc hoàn nhiều lần |
| Điểm chốt | Phiên báo giá, lúc xác nhận đặt hàng hoặc mốc khác | Trang khách, kho và hồ sơ hoàn dùng ba phiên giá khác nhau |
| Sau hủy/trả | Giữ phân bổ cũ hay xét lại; phí và ngưỡng xử lý riêng ra sao | Hủy một món làm khách bị thu thêm ngoài dự kiến |
| Nguồn tài trợ | Phần người bán, nền tảng hoặc bên khác chịu | Đối soát đúng tổng với khách nhưng sai bên gánh ưu đãi |

Đặc tả không được chỉ ghi “chia theo tỷ lệ” vì tỷ lệ luôn cần một mẫu số. Câu đủ rõ hơn là: “Phân bổ khoản giảm toàn đơn áp dụng thực tế theo giá trị sau giảm riêng của các dòng thuộc phạm vi; không tính phí giao và các dòng bị loại. Làm tròn xuống đến một đồng, phân phối phần dư theo phần lẻ giảm dần, hòa thì theo mã dòng ổn định.”

Nếu có giới hạn giảm riêng từng dòng ngoài giới hạn tổng, phải quy định cách xử lý phần chưa phân bổ. Không tự chia theo một công thức, cắt những dòng vượt trần rồi để thất thoát phần còn lại. Bộ chính sách mẫu của bài **không có trần bổ sung riêng cho từng dòng**, nên không cần suy một cơ chế phân phối lại ngoài những bước đã nêu.

## 4. Chính sách mẫu dùng xuyên suốt

Cửa hàng Mộc dùng chương trình `ORDER100`. Đây là chính sách giả định của bộ dữ kiện, không phải quy tắc chung cho mọi mã giảm:

- Giảm cố định 100.000 đồng cho phần hàng đủ điều kiện có tổng **sau giảm riêng dòng** từ 800.000 đồng trở lên.
- Giảm riêng áo cố định 30.000 đồng mỗi chiếc và bình 40.000 đồng mỗi chiếc; không có ngưỡng số lượng cho hai khoản giảm riêng này trong các ca của đơn Mộc. Vì vậy giảm lượng áo từ 2 xuống 1 trước chốt làm giảm riêng dòng áo từ 60.000 xuống 30.000, không xóa hoặc giữ nguyên cả 60.000.
- Ngưỡng và cơ sở chia đều chỉ gồm những dòng tham gia chương trình. Phí giao, sản phẩm bị loại và quà tặng giá 0 không đóng góp.
- Nếu đủ điều kiện thì mức áp dụng thực tế là 100.000, không vượt cơ sở hợp lệ. Nếu không đủ điều kiện thì không áp dụng khoản này; không tự giảm một phần mệnh giá để coi như vẫn đạt chương trình.
- Chia theo tỷ trọng giá trị sau giảm riêng của từng dòng đủ điều kiện. Không chia đều theo số dòng và không lấy giá niêm yết làm trọng số.
- Làm tròn theo phương pháp phần dư ở mục 6. Mã dòng ổn định được dùng phân xử trường hợp phần lẻ bằng nhau.
- Phân bổ tiếp đến từng đơn vị hàng để xử lý số lượng bị hủy/trả. Thứ tự đơn vị nội bộ trong cùng dòng phải ổn định; không phụ thuộc thứ tự khách nhấn nút.
- Khi khách chấp nhận đơn, lưu nguyên ảnh chụp giá, giảm riêng và giảm toàn đơn của từng dòng. Sau hủy/trả một phần hợp lệ, **giữ giá thực trả đơn vị đã chốt**, không xét lại ngưỡng 800.000 cho phần giữ.
- Phí giao 30.000 đồng không thuộc khoản giảm toàn đơn. Khi còn giao một phần hàng thì không hoàn phí; hủy toàn bộ trước giao thì bỏ phí theo chính sách mẫu.
- Gửi lại cùng yêu cầu đặt hàng, cùng quyết định hủy hoặc cùng bản tin tiền không làm phát sinh phân bổ hay quyền hoàn thứ hai.

Chính sách giữ giá sau hủy/trả là một lựa chọn thiết kế của ví dụ. Nếu nhà bán muốn thu hồi ưu đãi khi không còn đạt ngưỡng, phải đặc tả riêng số điều chỉnh, sự đồng ý cần thiết và cách hiển thị; không âm thầm tính lại dưới tên “phân bổ”.

## 5. Bộ số liệu và phép chia theo dòng

### 5.1. Giá của đơn `MOC-PB-001`

Khách chấp nhận giỏ gồm các dòng sau. Các giá trị “giảm riêng” là tổng của cả dòng, không phải giảm thêm cho từng đơn vị.

| Mã dòng | Hàng | Lượng | Giá trước giảm | Giảm riêng dòng | Còn lại trước ORDER100 | Thuộc ORDER100? |
|---|---|---:|---:|---:|---:|---|
| L10 | Áo, 300.000/áo | 2 | 600.000 | 60.000 | 540.000 | Có |
| L20 | Bình | 1 | 400.000 | 40.000 | 360.000 | Có |
| L30 | Phụ kiện bị loại theo chương trình | 1 | 100.000 | 0 | 100.000 | Không |
| L40 | Quà tặng giá 0 | 1 | 0 | 0 | 0 | Không |
| Tổng hàng | | 5 | **1.100.000** | **100.000** | **1.000.000** | Cơ sở hợp lệ **900.000** |

Số lượng 5 gồm hai áo, một bình, một phụ kiện và một quà tặng; không dùng tổng số lượng này làm trọng số. Cơ sở hợp lệ là `540.000 + 360.000 = 900.000`, đủ ngưỡng 800.000. Phụ kiện vẫn thuộc đơn và khách vẫn phải trả 100.000, nhưng không góp vào ngưỡng hoặc mẫu số phân bổ của chương trình.

### 5.2. Công thức trong phạm vi chính sách mẫu

Đặt:

- `b_i`: cơ sở của dòng đủ điều kiện i, sau giảm riêng và trước khoản toàn đơn đang chia.
- `B`: tổng `b_i` của các dòng tham gia.
- `D`: khoản giảm toàn đơn **áp dụng thực tế** cần phân bổ.
- `d_i`: giảm cuối cùng của dòng i sau xử lý phần dư.

Phần chưa làm tròn của dòng i là `D × b_i / B`. Dòng không thuộc phạm vi nhận `d_i = 0`, kể cả khi giá của nó lớn hơn những dòng khác. Trong bộ chính sách này, `0 ≤ D ≤ B`; các cơ sở không âm. Khi `B = 0`, không được thực hiện phép chia hoặc tự gán giảm cho phí giao.

| Dòng | Cơ sở b_i | Tỷ trọng trong B | Giảm ORDER100 | Giá thực trả dòng |
|---|---:|---:|---:|---:|
| L10 | 540.000 | 60% | 60.000 | 480.000 |
| L20 | 360.000 | 40% | 40.000 | 320.000 |
| L30 | Không tham gia | Không tham gia | 0 | 100.000 |
| L40 | Không tham gia | Không tham gia | 0 | 0 |
| Tổng hàng | 900.000 được dùng chia | 100% trên phạm vi hợp lệ | **100.000** | **900.000** |

Tổng phải trả của đơn là `900.000 tiền hàng + 30.000 phí giao = 930.000`. Có hai lớp giảm riêng biệt: 100.000 giảm riêng dòng và 100.000 ORDER100. Không lấy 200.000 làm khoản ORDER100 để chia lại vì sẽ trừ lần nữa phần đã nằm trong giá sau giảm riêng.

Kiểm tra theo hai đường:

```text
Theo đầu đơn: 1.100.000 - 100.000 giảm riêng - 100.000 ORDER100 + 30.000 phí = 930.000
Theo dòng:    480.000 + 320.000 + 100.000 + 0 + 30.000 phí                 = 930.000
```

### 5.3. Vì sao các cách chia khác không dùng được ở ca này?

- Chia đều 50.000 cho hai dòng tham gia sẽ cho L10 ròng 490.000, L20 ròng 310.000. Tổng vẫn 930.000 nhưng trái tỷ trọng 60%/40% đã chọn.
- Chia theo giá trước giảm riêng là 600.000/400.000 tình cờ cũng cho 60%/40% trong bộ số liệu này. **Sự trùng kết quả không chứng minh dùng đúng cơ sở.** Cần thêm ca có mức giảm riêng khác tỷ lệ để phân biệt.
- Chia cho cả L30 làm phụ kiện được hưởng chương trình mà chính sách đã loại; đồng thời bớt quyền giảm ở L10, L20.
- Cộng phí giao vào mẫu số làm một phần ORDER100 biến thành giảm phí mà chưa có chính sách. Sau hủy một phần, hồ sơ hoàn rất dễ dùng sai phần phí.

Một bộ nghiệm thu tốt cần ca khiến hai cách sai cho kết quả khác, không chỉ ca thuận có số đẹp.

## 6. Làm tròn mà vẫn bảo toàn tổng giảm

### 6.1. Vì sao không làm tròn độc lập rồi bỏ qua chênh lệch?

Một khoản giảm hữu hạn chia theo tỷ lệ thường tạo phần lẻ nhỏ hơn đơn vị tiền. Nếu mỗi dòng tự làm tròn tới số gần nhất, tổng có thể lớn hơn hoặc nhỏ hơn D. Chênh lệch không tự biến mất vì giao diện đầu đơn vẫn hiển thị đúng mệnh giá; nó sẽ xuất hiện khi cộng hóa đơn, hủy từng dòng hoặc hoàn hết nhiều lần.

Chính sách mẫu dùng các bước có kết quả xác định:

1. Tính phần chính xác của mỗi dòng theo cùng B và D.
2. Lấy phần nguyên xuống một đồng cho mỗi dòng; lưu phần lẻ để so sánh.
3. Tính phần dư `R = D - tổng phần nguyên`.
4. Cấp thêm một đồng cho R dòng có phần lẻ lớn nhất, theo thứ tự giảm dần. Nếu phần lẻ bằng nhau, dùng mã dòng ổn định đã chốt.
5. Kiểm lại tổng `d_i = D`, từng `d_i` không âm và không vượt cơ sở của dòng trong phạm vi chính sách này.

Với tỷ lệ không âm và `D ≤ B`, cách chia này không cần tự cắt dòng vượt giá. Nếu đầu vào khiến kiểm tra không đạt, phải xem lại mức giảm thực tế, cơ sở hoặc chính sách; không sửa số tổng bằng một dòng chênh lệch không giải thích được.

### 6.2. Ví dụ nhỏ để nhìn rõ một đồng

Ba dòng đủ điều kiện có cùng cơ sở 10.001 đồng; tổng B là 30.003. Khoản giảm thực tế D là 1.000. Mỗi dòng có phần chính xác bằng một phần ba của 1.000, tức 333 đồng và một phần ba đồng. Không có phí hoặc giảm khác trong ví dụ độc lập này.

| Mã dòng ổn định | Phần nguyên | Xếp hạng phần lẻ | Nhận thêm từ R | Giảm cuối | Giá ròng |
|---|---:|---|---:|---:|---:|
| R10 | 333 | Hòa; mã đứng trước | 1 | 334 | 9.667 |
| R20 | 333 | Hòa; đứng thứ hai | 0 | 333 | 9.668 |
| R30 | 333 | Hòa; đứng thứ ba | 0 | 333 | 9.668 |
| Tổng | 999 | R = 1 | **1** | **1.000** | **29.003** |

Đây là số liệu nhỏ phục vụ kiểm tra làm tròn. Đổi thứ tự hiển thị giỏ từ R10–R20–R30 sang R30–R10–R20 không được làm 1 đồng chuyển sang R30. “Dòng đầu tiên” phải có danh tính ổn định, không phải vị trí trên một màn hình có thể sắp xếp lại.

### 6.3. Lưu căn cứ để giải thích, không chỉ lưu kết quả

Hồ sơ cần cho biết mẫu số, số giảm đang chia, phần trước làm tròn, phần nguyên, phần dư được nhận và phiên chính sách. Chỉ lưu d_i có thể đủ để cộng tổng nhưng không đủ để giải thích vì sao hai dòng cùng giá lệch nhau một đồng.

Không cần hiển thị mọi phần lẻ kỹ thuật cho khách. Giao diện phải hiển thị số giảm và số phải trả theo đơn vị tiền được chấp nhận; hỗ trợ và kiểm thử cần truy được căn cứ của chênh lệch một đồng. Màn hình chi tiết và màn hình hoàn phải đọc cùng một ảnh chụp đã chốt.

## 7. Từ dòng có nhiều sản phẩm đến quyền từng đơn vị

### 7.1. Lượng là phạm vi thực hiện, không chỉ là số nhân giá

L10 có hai áo, giảm riêng 60.000 cho dòng và ORDER100 60.000 cho dòng. Theo ca đều giá này, mỗi áo có:

| Thành phần trên một áo | Giá trị |
|---|---:|
| Giá trước giảm | 300.000 |
| Giảm riêng phân bổ đơn vị | 30.000 |
| Giảm ORDER100 phân bổ đơn vị | 30.000 |
| Giá thực trả đơn vị | **240.000** |

`2 × 240.000 = 480.000`, đúng tổng L10. Nếu hủy một áo hợp lệ sau chốt, căn cứ giá của đơn vị đó là 240.000, không phải 300.000 và không phải 270.000 sau giảm riêng nhưng trước ORDER100.

Không mặc định mọi đơn vị cùng dòng đều có thể dùng số trung bình làm tròn. Khi giảm dòng không chia hết theo lượng, phải phân bổ xuống đơn vị hoặc dùng một quy tắc lũy kế tương đương đã được xác định, sao cho xử lý hết lượng trả đúng toàn bộ giá ròng dòng.

### 7.2. Ví dụ giảm dòng không chia hết theo lượng

Dòng độc lập có ba sản phẩm cùng giá 10.000, không giảm riêng, nhận khoản giảm đã phân bổ là 10.000. Chia giảm xuống đơn vị bằng cùng phương pháp phần dư:

| Vị trí đơn vị ổn định | Giá gốc | Giảm đơn vị | Thực trả đơn vị |
|---|---:|---:|---:|
| U1 | 10.000 | 3.334 | 6.666 |
| U2 | 10.000 | 3.333 | 6.667 |
| U3 | 10.000 | 3.333 | 6.667 |
| Tổng | 30.000 | **10.000** | **20.000** |

Vị trí đơn vị là danh tính nghiệp vụ của phần lượng được xử lý, không bắt buộc sản phẩm phải có số sê-ri vật lý. Với hàng đồng nhất không nhận diện chiếc cụ thể, chính sách mẫu chọn đơn vị chưa xử lý có thứ tự nội bộ nhỏ nhất khi chấp nhận hủy/trả. Một lần xử lý lượng 2 phải lấy cùng hai vị trí như hai lần xử lý lượng 1 liên tiếp, nếu các điều kiện khác không đổi.

Như vậy hoàn lần lượt ba đơn vị là 6.666, 6.667, 6.667; tổng 20.000. Không tính `20.000 / 3`, làm tròn 6.667 rồi trả ba lần thành 20.001. Cũng không để mỗi yêu cầu tự chọn lại U1 vì sẽ dùng cùng một quyền giá nhiều lần.

### 7.3. Kiểm số lượng và số tiền cùng nhau

Mỗi phần hủy/trả được chấp nhận phải gắn với lượng chưa xử lý và giá của chính phần đó. Gửi lại cùng yêu cầu không tiêu thụ vị trí đơn vị tiếp theo. Yêu cầu mới cho một đơn vị khác cần có phạm vi hợp lệ riêng; không coi mã mới là đủ quyền hoàn nếu toàn bộ lượng đã được xử lý.

Bảng phân bổ không tự làm hàng trả bán được. Tiền hoàn theo giá thực trả, còn nhập lại nguồn khả dụng phụ thuộc nhận hàng và kết quả chất lượng. Hai luồng có thể khác thời điểm mà vẫn cùng gắn với một phần lượng.

## 8. Nhiều khoản ưu đãi và các ranh giới phải giữ

### 8.1. Tính từng khoản theo thứ tự, không gộp mất nguồn

Giả sử ngoài ORDER100, một chương trình thứ hai được phép giảm 10% trên phần L10, L20 **còn lại sau ORDER100**. Đây là nhánh mở rộng độc lập; không tự thêm vào đơn gốc của mục 5.

- Sau giảm riêng, cơ sở ban đầu là 900.000.
- ORDER100 đã chia L10 60.000 và L20 40.000, còn 480.000 và 320.000.
- Cơ sở chương trình thứ hai là 800.000; giảm 10% bằng 80.000.
- Khoản thứ hai chia L10 48.000, L20 32.000.
- Giá ròng L10 là 432.000; L20 288.000; L30 100.000; L40 0; cộng phí 30.000, tổng đơn mở rộng là **850.000**.

Nếu tính 10% trên 900.000 thì ra 90.000, khác chính sách đã chọn. Nếu lấy tổng giảm 180.000 rồi chia mà xóa hai nguồn, có thể tình cờ ra đúng tổng ở ca cùng tỷ trọng nhưng mất căn cứ đối soát và xử lý quy tắc từng chương trình.

Phải lưu giảm riêng từng chương trình theo dòng. Nếu chương trình sau có phạm vi khác, mẫu số của nó cũng khác; không tái sử dụng tỷ trọng của chương trình trước chỉ vì cùng một đơn.

### 8.2. Giảm phí giao không tự trở thành giảm hàng

Một mã giảm phí giao 20.000 tác động lên nghĩa vụ phí. Không chia 20.000 ấy vào L10, L20 để biến giá hoàn hàng thành thấp hơn. Nếu một chương trình gồm cả phần giảm hàng và giảm phí, phải tách hai thành phần theo chính sách trước khi phân bổ vào các đối tượng tương ứng.

Tương tự, điểm hoặc số dư dùng trả tiền không mặc nhiên là giảm giá. Nếu đó là nguồn thanh toán, phải giữ tổng nghĩa vụ và phân bổ nguồn thu riêng; nếu đó là ưu đãi giảm giá theo chương trình, cần nêu rõ bản chất. Không để cùng 50.000 vừa giảm nghĩa vụ vừa được tính là một khoản khách đã trả.

### 8.3. Bộ, quà tặng và nhiều bên bán

- **Bộ sản phẩm:** chọn cấp cha hoặc các thành phần làm cơ sở theo chính sách, không cộng cả giá bộ và giá thành phần vào B. Nếu có trả từng thành phần, cần giá trị phân bổ xuống cấp được phép trả.
- **Quà tặng giá 0:** không nhận trọng số theo giá trong chính sách mẫu. Việc phải trả lại quà khi trả hàng là quy tắc quyền hưởng khác, không được tự biến thành một khoản giảm âm trên dòng quà.
- **Nhiều người bán:** điều kiện và bên tài trợ có thể theo nhóm người bán. Không gom toàn bộ đơn thành một B nếu chương trình chỉ áp dụng cho một nhóm. Tổng với khách và số bên nào chịu phải cùng đối chiếu được.
- **Lượng theo cân/đo:** phải chốt lượng xác nhận, độ chính xác và cách điều chỉnh khi lượng thực giao khác. Không dùng thứ tự đơn vị nguyên của mục 7 cho một lượng lẻ mà chưa có quy tắc.

Các tình huống này chỉ ra ranh giới cần hỏi, không thay đổi phạm vi và công thức của bộ dữ kiện Mộc.

## 9. Điểm chốt, thay đổi giỏ và gửi lại yêu cầu

### 9.1. Trước khi khách chấp nhận đơn

Nếu khách thêm, bỏ hoặc đổi số lượng, phiên giỏ mới có thể làm thay đổi ngưỡng, B, D và d_i. Cần tính lại trên **một phiên đầu vào nhất quán**, cho khách biết tổng mới và lấy xác nhận theo luồng áp dụng. Không sửa một dòng rồi giữ giảm của các dòng khác từ phiên cũ để cộng cho đủ mệnh giá.

Ví dụ trước khi đặt, khách bỏ một áo: cơ sở L10 còn 270.000 và L20 360.000, tổng hợp lệ 630.000. Với chính sách ORDER100, phiên mới không đủ 800.000 nên D bằng 0. L10 ròng 270.000, L20 360.000, L30 100.000, phí 30.000; tổng phiên mới 760.000. Không giữ lại 70.000 giảm theo một phép “chia phần còn lại” tự đặt.

### 9.2. Sau khi khách đã chấp nhận đơn

Cùng hành động giảm một áo nhưng sau chốt đi theo chính sách hủy/trả của đơn, không còn là sửa giỏ chưa chấp nhận. Trong ca Mộc, giá thực trả áo đã chốt là 240.000. Chấp nhận hủy một áo làm giá trị phần còn thực hiện giảm 240.000; không tính lại ngưỡng và không tăng giá của bình hoặc áo còn lại.

Nếu một doanh nghiệp chọn xét lại ngưỡng sau hủy, đây là mô hình khác. Đặc tả phải có ảnh chụp gốc, điều chỉnh có nguyên nhân, quyền hoàn mới và nội dung khách phải được biết. Không sửa phân bổ gốc để làm như đơn luôn có giá mới ngay từ đầu.

### 9.3. Gửi lại không phải áp dụng mã lần nữa

Cùng yêu cầu xác nhận đơn được gửi lại từ hai tab phải tham chiếu cùng phiên đầu vào và cùng kết quả phân bổ đã chấp nhận. Không trừ ORDER100 hai lần; không dùng thêm lượt mã và không giữ hàng lần hai. Nếu cùng danh tính yêu cầu nhưng số lượng hoặc chính sách khác, đó là xung đột cần xử lý, không phải bản lặp được quyền ghi đè.

Một thông báo thanh toán lặp cũng không kích hoạt tính lại giá từ giỏ hiện tại. Nó chỉ bổ sung hoặc đối chiếu bằng chứng cho khoản thu tương ứng. Một khoản thu thật thứ hai cần được ghi đủ và xử lý tiền thừa, nhưng không nhân đôi D hoặc quyền mua hàng.

## 10. Ví dụ hoàn chỉnh: chốt giá rồi hủy một áo

### 10.1. Đầu vào và diễn biến chính

Dùng đúng đơn MOC-PB-001 của mục 5. Chưa có ưu đãi thứ hai ở mục 8; phí 30.000 và chính sách giữ giá sau hủy vẫn có hiệu lực. Nguồn hàng ban đầu cho phép giữ đủ hai áo, một bình cuối, một phụ kiện và quà tặng. Đơn chỉ được xác nhận có hàng sau khi quyền giữ tương ứng hợp lệ; phân bổ tiền không tự bảo đảm tồn.

| Bước | Sự kiện | Kết quả giá và tiền | Kết quả lượng/quyền cần giữ |
|---|---|---|---|
| P1 | Tính giỏ đúng phiên | B = 900.000; D = 100.000; giá phải trả 930.000 | Chưa từ bảng giá mà tự hứa có bình cuối |
| P2 | Đủ quyền hàng và khách chấp nhận đơn | Chốt L10 giảm 60.000, L20 giảm 40.000; áo 240.000/đơn vị | Một đơn, giữ đúng lượng; chuyển quyền theo chính sách, không giữ thêm |
| P3 | Khoản thu C1 xác minh 930.000 | Lịch sử thu C1 = 930.000; không coi phân bổ là khoản thu thứ hai | Chưa giao phần không còn hợp lệ dù tiền đã đủ |
| P4 | Trước giao, chấp nhận hủy một áo | Nghĩa vụ phần còn thực hiện 690.000; quyền hoàn 240.000 | Hủy đúng một áo; thu hồi quyền giao và nhả giữ chỗ của đúng lượng đó một lần |
| P5 | Yêu cầu hoàn RF1 240.000 được gửi, chưa rõ kết quả | Đã hoàn thành công vẫn 0; 240.000 tiếp tục là nghĩa vụ chờ xử lý | Một áo còn lại, bình và phụ kiện vẫn được xét thực hiện theo quyền hiện hành |
| P6 | Kiểm quyền hiện hành rồi giao phần còn lại | Phần giữ hợp lệ là 240.000 + 320.000 + 100.000 + 30.000 = 690.000 | Không giao áo đã hủy; bình cuối chỉ được bàn giao theo một quyền |
| P7 | RF1 được xác nhận hoàn thành | Thu 930.000, hoàn 240.000, thu ròng 690.000 | Không phục hồi lượng áo hủy hoặc lượt mã chỉ vì hoàn xong |
| P8 | Yêu cầu P2, quyết định P4 và bản tin C1/RF1 tới lại | Mọi tổng và phân bổ cũ giữ nguyên | Không thêm đơn, hủy đơn vị thứ hai, giữ bình thứ hai hoặc giao lại |

Kiểm tiền cuối: giảm toàn đơn gốc vẫn giải thích được là 60.000 cho L10 và 40.000 cho L20. Một nửa L10 đã hủy mang giá gốc 300.000, giảm riêng 30.000 và giảm ORDER100 30.000, nên quyền hoàn là 240.000. Phần giữ còn một áo có cùng cơ cấu; không chuyển 30.000 giảm của áo hủy sang bình hoặc áo còn lại.

Đối chiếu thu và hoàn phải đi theo giao dịch thực. Nếu RF1 chưa rõ, không mở một lệnh hoàn độc lập cùng 240.000 chỉ vì khách hỏi lại. Việc lưu giá thực trả không thay thế việc kiểm quyền hoàn, hạn mức nguồn và trạng thái của lần thực hiện trước.

### 10.2. Những lựa chọn thiết kế giải thích được kết quả

1. **Cơ sở sau giảm riêng:** cùng ảnh chụp giải thích B = 900.000 và quyền 60%/40%; không trừ lại giảm riêng khi xử lý hủy.
2. **Loại dòng không tham gia khỏi mẫu số:** phụ kiện giữ đúng 100.000, quà 0; không làm lệch quyền của áo và bình.
3. **Giữ giá đơn vị sau chốt:** hủy một áo dùng 240.000, không xét lại ngưỡng khiến phần còn lại tăng giá bất ngờ.
4. **Tách giá, tiền và lượng:** có bảng phân bổ không có nghĩa đã thu; đã thu không có nghĩa được giao chiếc cuối đã thuộc quyền người khác; đã hoàn không có nghĩa hàng trả đủ chất lượng bán lại.
5. **Giữ danh tính tác động:** cùng yêu cầu cũ trả kết quả cũ. Quyền giá của một áo chỉ được dùng một lần cho quyết định hủy/trả tương ứng.

### 10.3. Nhánh thay thế không cộng vào chuỗi chính

Nếu trước P2 khách đã bỏ một áo thì áp dụng phiên giỏ mới 760.000 ở mục 9.1, không dùng giá 690.000 của nhánh hủy sau chốt. Nếu P2 không thể chốt vì bình cuối đã được người khác giữ, không xác nhận đơn có bình chỉ vì P1 tính ra 930.000. Nếu C1 vẫn bị thu trong một nhánh không thực hiện toàn đơn và chính sách hoàn toàn bộ áp dụng, phải giải quyết 930.000 đã thu theo nguồn; không chỉ hoàn 240.000 như nhánh hủy một áo.

Ba nhánh khác nhau ở thời điểm chấp nhận và phạm vi hàng còn thực hiện. Không cộng số 760.000 của phiên giỏ mới, quyền hoàn 240.000 của đơn đã chốt và hoàn toàn bộ 930.000 vào một hồ sơ duy nhất.

## 11. Dữ liệu bàn giao và bộ tiêu chí nghiệm thu

### 11.1. Một kết quả phân bổ cần truy được những gì?

BA không cần áp đặt tên bảng hoặc công nghệ lưu trữ để yêu cầu các quan hệ sau:

| Nhóm thông tin | Căn cứ cần giữ |
|---|---|
| Phiên nghĩa vụ | Mã đơn/ý định mua, phiên giá được chấp nhận, tiền tệ và thời điểm chốt |
| Phiên chính sách | Mã chương trình, điều kiện, thứ tự ưu đãi, cơ sở và quy tắc làm tròn |
| Dòng | Mã dòng ổn định, lượng, giá trước giảm, giảm riêng và lý do có/không tham gia |
| Tính phân bổ | B, D, trọng số, phần chưa làm tròn, phần dư nhận và d_i cuối |
| Đơn vị hoặc phần lượng | Quan hệ với dòng, giảm/giá ròng của lượng và số đã xử lý |
| Thành phần ngoài hàng | Phí giao, giảm phí và điều chỉnh riêng; không trộn vào D nếu không thuộc phạm vi |
| Điều chỉnh sau chốt | Quyết định hủy/trả, lượng bị ảnh hưởng, phiên gốc và quyền tiền liên quan |
| Bằng chứng tiền | Khoản thu, nguồn, lần hoàn và kết quả; không suy từ số giá trên đơn |

Đổi tên hoặc sắp xếp sản phẩm trên giao diện không đổi mã dòng dùng phân xử phần dư của phiên đã chốt. Nếu tách/gộp dòng khi vận hành, phải giữ quan hệ về phân bổ nguồn, không chạy chia lại theo cấu trúc hiển thị mới.

### 11.2. Tiêu chí theo kết quả quan sát được

| Mã | Cho trước – Khi | Kết quả bắt buộc |
|---|---|---|
| PB01 | Giỏ mục 5, chương trình ORDER100 hợp lệ; tính phân bổ | B = 900.000, D = 100.000; L10 nhận 60.000, L20 nhận 40.000; L30, L40 nhận 0 |
| PB02 | Cùng giỏ, tính tổng sau chia | Tổng giá ròng hàng 900.000; cộng phí 30.000 thành 930.000; hai đường đối chiếu cho cùng kết quả |
| PB03 | Phụ kiện bị loại tăng giá từ 100.000 lên 150.000 trước chốt, các điều kiện khác không đổi | B và giảm L10/L20 không đổi; nghĩa vụ đơn tăng 50.000, không giảm bớt quyền của dòng tham gia |
| PB04 | Hai dòng đủ điều kiện có cơ sở sau giảm riêng 400.000 và 200.000, ngưỡng của ca thử riêng đã đủ, D = 60.000 | Chia 40.000 và 20.000; không dùng giá niêm yết nếu nó cho tỷ trọng khác |
| PB05 | Ba dòng 10.001, D = 1.000 như mục 6 | Tổng giảm đúng 1.000; dòng có mã ưu tiên nhận 334, hai dòng còn lại 333 |
| PB06 | PB05 đã chốt; đảo thứ tự hiển thị hoặc gửi lại cùng đầu vào | Từng mã dòng giữ số cũ; không đổi người nhận 1 đồng hoặc tạo lần giảm mới |
| PB07 | Không có dòng tham gia có cơ sở dương | Không chia cho 0; không tự chuyển mệnh giá sang phí; trả kết quả không áp dụng theo chính sách |
| PB08 | Trước đặt, bỏ một áo ở đơn gốc | Phiên mới B = 630.000, D = 0 và tổng 760.000; phải phản ánh phiên mới trước khi chấp nhận |
| PB09 | Đơn gốc đã chốt và thu đủ; hủy một áo được chấp nhận | Quyền hoàn 240.000; phần còn thực hiện 690.000; không tăng giá bình do hụt ngưỡng |
| PB10 | PB09 đã có; cùng quyết định hủy gửi lại | Không hủy áo thứ hai, không tăng quyền hoàn, không phân bổ lại D |
| PB11 | Dòng 3 đơn vị ở mục 7; xử lý hết bằng ba lần lượng 1 | Giá xử lý lần lượt 6.666, 6.667, 6.667; tổng 20.000; cùng yêu cầu lặp không chuyển vị trí |
| PB12 | Cùng dòng đó; xử lý lượng 2 một lần so với hai lần lượng 1 hợp lệ | Tổng giá của hai đơn vị đều 13.333 theo thứ tự đã chốt; không phụ thuộc cách chia yêu cầu |
| PB13 | Nhánh chương trình thứ hai mục 8 được phép cộng dồn | Cơ sở lần hai 800.000, giảm 80.000, tổng cuối 850.000; lưu riêng hai khoản giảm |
| PB14 | Một bản tin thu được gửi lại sau khi danh mục đổi giá | Không tính lại giá từ danh mục; chỉ đối chiếu khoản thu theo nghĩa vụ đã chấp nhận |
| PB15 | Cùng mã yêu cầu đặt nhưng lượng hoặc phiên chính sách khác | Nhận diện xung đột; không ghi đè ảnh chụp và không trừ mã lần hai |
| PB16 | Hai người cùng mua bình cuối, chỉ một quyền giữ hợp lệ | Chỉ bên đủ quyền được chấp nhận có bình; bảng phân bổ đúng không vượt quyền tồn |
| PB17 | Quyền hoàn 240.000, RF1 chưa rõ rồi cùng yêu cầu tới lại | Giữ cùng nghĩa vụ/lần xử lý; không báo hoàn xong và không gửi khoản độc lập để né chờ |
| PB18 | Hủy toàn bộ trước giao theo nhánh riêng, đã thu 930.000 và chưa hoàn | Giá trị còn thực hiện bằng 0; xử lý hoàn toàn bộ 930.000 theo nguồn; không cộng thêm hoàn một áo của nhánh khác |

Các ca PB04 và PB05 dùng dữ kiện độc lập để phân biệt cơ sở và làm tròn, không thay ngưỡng ORDER100 của giỏ chính. Ghi rõ điều này trong hồ sơ kiểm thử để không dùng một ca có B = 600.000 làm bằng chứng rằng ORDER100 đã đủ ngưỡng 800.000.

## 12. Lỗi thường gặp và cách sửa

| Lỗi | Hệ quả nghiệp vụ | Cách sửa |
|---|---|---|
| “Theo tỷ lệ” nhưng không định nghĩa cơ sở | Hai đội đều cho kết quả có lý nhưng khác quyền từng dòng | Chốt b_i, phạm vi, thời điểm và mẫu số B |
| Chia cả mệnh giá quảng cáo khi chương trình chưa đủ điều kiện | Dòng có giá âm hoặc khách được hứa giảm không hợp lệ | Xác định D thực tế trước khi chia |
| Trừ lại giảm riêng khi chia khoản toàn đơn | Giá phải trả thấp hơn cam kết và sai tổng | Giữ giảm riêng và từng khoản toàn đơn thành thành phần khác nhau |
| Mọi dòng cùng chia, kể cả hàng bị loại | Sai giá hoàn của cả dòng có và không tham gia | Lưu lý do đủ điều kiện đến dòng/phần lượng |
| Lấy phí giao làm mẫu số mà chính sách không cho | Giảm hàng biến thành giảm phí | Tách phí và chương trình phí khỏi khoản giảm hàng |
| Làm tròn từng dòng độc lập | Tổng dòng lệch D; hoàn hết lệch đầu đơn | Dùng quy tắc phân phối phần dư và đối chiếu tổng |
| Cấp phần dư theo vị trí trên màn hình | Cùng đơn đổi tiền khi sắp xếp hoặc tải lại | Dùng mã dòng/đơn vị ổn định của phiên chấp nhận |
| Cắt phần vượt trần nhưng không xử lý số còn lại | Khách không nhận đủ D hoặc tổng không khớp | Đặc tả trần và quy tắc phân phối lại; không tự vá ngoài chính sách |
| Dùng trung bình đơn vị làm tròn cho mọi lần trả | Trả hết thiếu/thừa một vài đồng | Phân bổ đơn vị hoặc quy tắc lũy kế tương đương, giữ lượng đã xử lý |
| Sau hủy âm thầm chia lại toàn bộ | Phần giữ tăng giá hoặc quyền hoàn khác lời hứa | Tách sửa giỏ trước chốt khỏi điều chỉnh sau chốt; giữ lịch sử |
| Dùng giảm giá như tiền đã thu | Đánh dấu đủ tiền và cho giao sai | Tách nghĩa vụ giá, khoản thu và điều kiện hàng |
| Cùng yêu cầu lặp áp dụng mã lần nữa | Giảm hai lần, dùng lượt mã và giữ hàng thêm | Giữ kết quả cho danh tính yêu cầu/phiên, xử lý xung đột nội dung |
| Hai khoản thu thật làm nhân quyền ưu đãi | Tạo đơn/giảm mới thay vì trả tiền thừa | Ghi tiền thật riêng, phân bổ theo một nghĩa vụ được chấp nhận |
| Hoàn theo giá niêm yết hoặc giá hôm nay | Trả lại tiền khách chưa từng trả, hoặc thiếu quyền đã chốt | Dùng giá thực trả phần lượng từ ảnh chụp nguồn |
| Hoàn xong là đưa hàng trả vào khả dụng | Hàng chưa kiểm chất lượng lại được bán | Giữ luồng tiền, nhận trả và chất lượng độc lập |
| Gộp mọi nguồn tài trợ thành một số không truy được | Đối soát nền tảng/người bán sai dù khách trả đúng | Lưu từng thành phần giảm theo nguồn và dòng |

## 13. Bài thực hành

Các bài dưới đây dùng chính sách riêng nêu trong từng đề. Chúng không được cộng vào đơn MOC-PB-001 và không tự kế thừa ngưỡng 800.000 nếu đề không nói.

### Bài 1. Phân biệt cơ sở sau giảm với giá niêm yết

Đơn có A: một sản phẩm niêm yết 300.000, giảm riêng 60.000; B: một sản phẩm niêm yết 200.000, giảm riêng 40.000; C: một phụ kiện 100.000 bị loại. Phí giao 25.000. Mã giảm toàn đơn thực tế 80.000 đã được xác định hợp lệ; chính sách chia theo phần còn lại sau giảm riêng của A và B, không chia cho C hoặc phí. Không có giảm khác.

Nộp bảng cơ sở, tỷ trọng, giảm và giá ròng; tổng phải trả; nêu vì sao nhìn thấy đúng tổng chưa đủ chứng minh đúng chính sách. Đề xuất thêm một thay đổi số liệu để phát hiện người làm dùng giá niêm yết thay cơ sở sau giảm riêng.

<details>
<summary>Tự đối chiếu Bài 1</summary>

Cơ sở A = 240.000, B = 160.000, tổng 400.000. A nhận 48.000, B nhận 32.000. Giá ròng A = 192.000, B = 128.000, C = 100.000. Tiền hàng 420.000; cộng phí 25.000, tổng phải trả **445.000**. Dùng giảm riêng tổng 100.000 rồi chia thêm 180.000 thay cho 80.000 là trừ hai lần.

Cả cơ sở sau giảm riêng và giá niêm yết ở đề hiện tại đều có tỷ trọng 60%/40%, nên ca này chưa phân biệt được lỗi chọn cơ sở. Một ca bổ sung: chỉ đổi giảm riêng A thành 100.000, giữ B giảm riêng 40.000 và D thực tế 80.000 đã hợp lệ. Khi đó cơ sở đúng A/B là 200.000/160.000; phân bổ chính xác A = 44.444 và bốn phần chín đồng, B = 35.555 và năm phần chín đồng. Sau phần dư, A nhận **44.444**, B nhận **35.556**. Dùng giá niêm yết vẫn ra 48.000/32.000 và bị phát hiện. Phải nêu rõ D được xác định hợp lệ cho ca thử riêng thay vì suy ngưỡng từ đơn gốc.

</details>

### Bài 2. Phần dư không đi theo dòng đang đứng đầu

Ba dòng đủ điều kiện có cơ sở tương ứng R10 = 333, R20 = 333, R30 = 334 đồng. D thực tế = 101 đồng; không có phí hoặc giảm khác. Chính sách phần dư như mục 6; hòa thì R10 trước R20. Các giá trị nhỏ chỉ dùng kiểm tra số học. Sau khi chấp nhận, giao diện sắp xếp lại R30 đứng đầu và cùng yêu cầu được gửi lại.

Tính phần chính xác, phần nguyên, R, số giảm cuối và giá ròng từng dòng. Nêu kết quả sau sắp xếp/gửi lại. Viết ba tiêu chí nghiệm thu về tổng, hòa phần lẻ và tính ổn định.

<details>
<summary>Tự đối chiếu Bài 2</summary>

B = 1.000. Phần chính xác lần lượt là 33,633; 33,633; 33,734 đồng. Phần nguyên 33/33/33, tổng 99 nên R = 2. R30 có phần lẻ lớn nhất nhận một đồng; R10 thắng hòa với R20 nhận một đồng còn lại. Giảm cuối R10 = **34**, R20 = **33**, R30 = **34**; tổng **101**. Giá ròng 299, 300, 300; tổng **899**.

Sau sắp xếp hoặc gửi lại, cùng mã dòng giữ cùng kết quả. Ba tiêu chí: (1) tổng giảm 101 và tổng ròng 899; (2) R30 được ưu tiên phần lẻ trước, sau đó R10 thắng hòa, không cấp cả hai đồng cho một dòng theo phỏng đoán; (3) đổi vị trí và gửi lại cùng yêu cầu không đổi tiền hoặc tạo lần áp dụng mã khác. Chỉ kiểm tổng sẽ không phát hiện việc chuyển sai một đồng từ R10 sang R20.

</details>

### Bài 3. Trả hết một dòng theo nhiều lần

Dòng T có ba sản phẩm cùng giá 100.000; giảm toàn đơn đã phân bổ vào dòng này là 10.001 đồng, không có giảm riêng hoặc phí trong phạm vi bài. Chia giảm đơn vị bằng phương pháp phần dư, hòa theo U1, U2, U3. Với hàng không có số sê-ri, chính sách dùng vị trí chưa xử lý nhỏ nhất. Đơn đã thu đủ giá ròng; trả cả ba sản phẩm đều được chấp nhận theo chính sách. Khách gửi ba yêu cầu khác nhau, mỗi yêu cầu lượng 1; yêu cầu thứ nhất còn được gửi lại một lần.

Tính giảm và giá ròng mỗi đơn vị, tổng quyền hoàn khi xử lý hết; chỉ ra kết quả của bản gửi lại và so sánh với một yêu cầu trả lượng 2 đầu tiên. Không tự coi gửi lệnh hoàn là hoàn xong.

<details>
<summary>Tự đối chiếu Bài 3</summary>

Mỗi phần giảm chính xác là 3.333 và hai phần ba đồng. Phần nguyên tổng 9.999, dư 2; U1/U2 nhận thêm một đồng. Giảm U1 = 3.334, U2 = 3.334, U3 = 3.333. Giá ròng lần lượt **96.666; 96.666; 96.667**, tổng **289.999**.

Yêu cầu thứ nhất gắn U1 có quyền tiền 96.666. Bản gửi lại giữ U1, không chuyển sang U2 và không tạo quyền hoàn mới. Hai yêu cầu hợp lệ tiếp theo xử lý U2 rồi U3; tổng quyền hoàn hết dòng là 289.999, không vượt tiền ròng đã thu. Nếu một yêu cầu lượng 2 ngay từ đầu, nó dùng U1/U2, giá 193.332, bằng hai yêu cầu lượng 1 hợp lệ đầu tiên.

Hồ sơ cần giữ số lượng đã chấp nhận trả, nghĩa vụ hoàn và tiến độ từng lần thực hiện. Chưa có bằng chứng hoàn thành thì không cộng số đang xử lý vào đã hoàn; nếu mất phản hồi thì tra hồ sơ cũ trước, không gửi khoản độc lập vì thấy còn vị trí đơn vị.

</details>

### Bài 4. Cùng bớt một áo nhưng ở hai mốc khác nhau

Đơn độc lập của bài dùng đúng số liệu sau: L10 có 2 áo, mỗi áo 300.000 và giảm riêng 30.000/áo; L20 có 1 bình 400.000, giảm riêng 40.000; L30 là phụ kiện 100.000 bị loại khỏi chương trình; L40 là quà giá 0. Phí giao 30.000. ORDER100 giảm 100.000 khi tổng L10/L20 sau giảm riêng đạt 800.000; chia theo tỷ trọng sau giảm riêng, không chia cho L30/L40/phí. Trước chốt, giỏ đổi phải tính phiên mới; sau chốt, hủy một phần giữ giá thực trả đơn vị và không xét lại ngưỡng. Khi vẫn giao hàng còn lại, phí không hoàn. Không có khoản thu/hoàn hoặc ưu đãi khác ngoài dữ kiện từng nhánh.

Giỏ đủ ban đầu có cơ sở 900.000, phân bổ ORDER100 là 60.000 cho L10 và 40.000 cho L20, tổng phải trả 930.000. Xét hai nhánh **thay thế**:

- Nhánh A: khách bỏ một áo trước chấp nhận; phiên giỏ mới được tính lại, chưa thu.
- Nhánh B: khách đã chấp nhận và trả đủ 930.000; sau đó trước giao được chấp nhận hủy một áo. Các món còn lại vẫn được giao nên phí không hoàn. RF1 cho áo hủy đang chưa rõ.

Nộp bảng số phải trả/quyền hoàn/phân bổ cho mỗi nhánh; giải thích vì sao không được chọn giá thấp hơn tùy ý. Viết bốn tiêu chí nghiệm thu về ngưỡng trước chốt, giữ giá sau chốt, gửi lại hủy và bản tin thu lặp sau thay đổi danh mục.

<details>
<summary>Tự đối chiếu Bài 4</summary>

Nhánh A có cơ sở hợp lệ 270.000 + 360.000 = 630.000, không đủ ORDER100. D = 0, tổng phải trả phiên mới **760.000** gồm 270.000 + 360.000 + 100.000 + 30.000. Chưa thu nên không phát sinh hoàn chỉ từ việc bỏ một áo; phải hiển thị phiên mới trước xác nhận.

Nhánh B giữ giá đơn vị áo 240.000. Quyền hoàn **240.000**, phần còn thực hiện **690.000**. Phân bổ gốc vẫn có tổng ORDER100 100.000 với quan hệ một nửa L10 đã hủy và một nửa còn thực hiện; không chuyển giảm sang dòng khác. RF1 chưa rõ nên số đã hoàn thành công chưa được chứng minh; nghĩa vụ 240.000 vẫn còn theo hồ sơ thực tế.

Bốn tiêu chí mẫu: (1) A tính lại đúng B = 630.000 và D = 0, không lén giữ một phần mã; (2) B không xét lại ngưỡng để tăng giá món giữ, quyền áo hủy là 240.000; (3) cùng quyết định hủy tới lại không hủy áo thứ hai hoặc tạo thêm hoàn; (4) bản tin của khoản thu 930.000 tới lại khi danh mục đã đổi giá vẫn liên kết ảnh chụp đơn gốc, không tính lại giỏ và không tăng thu. Hai nhánh khác thời điểm cam kết, không phải hai cách tính được phép chọn sau khi biết cách nào rẻ hơn.

</details>

## 14. Câu hỏi tự kiểm tra

1. Vì sao kiểm tra tổng giảm bằng D chưa đủ kết luận phân bổ đúng chính sách?
2. Ngưỡng đủ điều kiện và mẫu số phân bổ có bắt buộc gồm cùng các thành phần không? Đặc tả phải chốt điều gì?
3. Vì sao cần mã dòng và vị trí đơn vị ổn định dù sản phẩm không có số sê-ri?
4. Một khoản giảm giá và một nguồn thanh toán cùng trị giá 50.000 khác nhau thế nào khi đối chiếu nghĩa vụ?
5. Khi tách dòng để đóng gói, vì sao không được tự chia lại khoản giảm đã chốt theo số dòng mới?
6. Vì sao bảng phân bổ hoàn chỉnh vẫn chưa đủ để cho phép giao hoặc báo khách đã nhận tiền hoàn?

<details>
<summary>Đáp án gợi ý câu hỏi tự kiểm tra 1–6</summary>

1. Nhiều cách chia có cùng tổng nhưng khác quyền từng dòng, như chia đều và chia theo trọng số. Phải kiểm cả phạm vi, cơ sở, thứ tự và phần dư; nếu không, tiền hoàn một món có thể sai dù tổng đơn đúng.
2. Không bắt buộc theo mọi mô hình. Phải xác định riêng thành phần góp vào ngưỡng và thành phần nhận giảm, cùng thời điểm trước/sau giảm khác; trong chính sách Mộc cả hai đều dùng L10/L20 sau giảm riêng. Không lấy một tổng đầu đơn làm mẫu số chỉ vì nó đã đủ ngưỡng.
3. Một đồng dư và một phần lượng đã xử lý phải gắn với đối tượng lặp lại được. Thứ tự màn hình hoặc lần nhấn nút có thể thay đổi; dùng danh tính ổn định giúp gửi lại không chuyển quyền sang đơn vị khác và trả hết vẫn khớp giá ròng dòng.
4. Giảm giá làm giảm nghĩa vụ theo chương trình; nguồn thanh toán đáp ứng nghĩa vụ còn tồn tại. Ghi cùng 50.000 vào cả hai sẽ vừa bớt giá vừa tăng số đã trả, tạo thiếu/thừa giả và căn cứ hoàn sai. Cần chốt bản chất trước khi cộng tổng.
5. Đóng gói thay đổi phạm vi vận hành, không tự đổi cam kết giá. Giữ quan hệ về dòng/đơn vị nguồn và phân bổ đã lưu; chia lại theo số dòng mới có thể chuyển phần dư, tính ưu đãi thêm hoặc làm giá hoàn phụ thuộc cách tách kiện.
6. Phân bổ chỉ xác định căn cứ giá. Giao còn cần quyền hàng và điều kiện tiền của phần hiện hành; hoàn cần quyết định hợp lệ, khoản thu/nguồn cùng kết quả thực hiện. Số quyền hoàn hoặc lệnh đã gửi chưa chứng minh tiền đã về khách.

</details>

## 15. Checklist nghiệm thu

- [ ] Xác định riêng phạm vi kiểm ngưỡng, dòng nhận giảm và cơ sở trọng số của đúng phiên chính sách.
- [ ] Chốt D áp dụng thực tế trước phân bổ; đầu vào không đủ điều kiện không được chia mệnh giá quảng cáo.
- [ ] Đối chiếu giảm riêng, từng khoản toàn đơn và giảm phí thành các thành phần không bị trừ hai lần.
- [ ] Kiểm tổng giảm dòng bằng D, tổng giá ròng cộng phí khớp nghĩa vụ và từng dòng không âm trong chính sách mẫu.
- [ ] Thử cơ sở bằng không, dòng bị loại, quà giá 0 và đổi giá dòng không tham gia; mẫu số không bị thay sai.
- [ ] Thử số lẻ và hòa phần dư; mã dòng nhận từng đồng giữ ổn định khi sắp xếp hoặc tải lại.
- [ ] Phân bổ xuống phần lượng; xử lý hết nhiều lần khớp giá ròng dòng và bản gửi lại không tiêu thụ đơn vị mới.
- [ ] Thử hai chương trình theo thứ tự và phạm vi khác nhau; lưu riêng nguồn, cơ sở và số giảm từng chương trình.
- [ ] Phân biệt sửa giỏ trước chốt với hủy/trả sau chốt; không tính lại ngưỡng hoặc sửa ảnh chụp ngoài chính sách đã chấp nhận.
- [ ] Gửi lại cùng yêu cầu không thêm giảm, đơn, lượt mã hoặc giữ chỗ; cùng mã khác nội dung được nhận diện xung đột.
- [ ] Thử sản phẩm cuối và tiền thu đến sau mất quyền hàng; giá đúng không cấp thêm hàng, hai khoản thu thật không nhân ưu đãi.
- [ ] Đối chiếu giá hoàn từng phần với nguồn thu và lần hoàn còn chờ; không báo đã hoàn, hoàn lặp hoặc bán lại hàng chưa kiểm chất lượng.

## 16. Chốt bản phân tích có thể sử dụng

Một bảng phân bổ hoàn chỉnh phải trả lời được bốn câu: khoản giảm nào đang được chia; dòng nào thuộc mẫu số và vì sao; từng đồng cuối cùng đã đi về đâu; phần lượng thay đổi sau chốt dùng lại căn cứ nào. Nếu chỉ chứng minh tổng giảm bằng mệnh giá mà không giải thích được tiền hoàn một đơn vị, công việc chưa kết thúc.

Đối với đơn Mộc, kết quả cốt lõi là B = 900.000, ORDER100 phân bổ 60.000/40.000, giá đơn 930.000 và áo thực trả 240.000. Hủy một áo sau chốt giữ phần còn lại 690.000 theo chính sách đã chọn. Các con số này phải đi cùng ảnh chụp đầu vào, danh tính dòng/đơn vị, phiên chính sách và quyết định hủy hợp lệ, không được tách thành những số cố định dùng cho mọi giỏ hàng.

Phân bổ đúng giúp khách nhìn được giá phải trả, người bán giải thích được quyền hoàn, nhóm triển khai kiểm tra được làm tròn và vận hành đối chiếu được nguồn ưu đãi. Nó không thay thế bằng chứng thu tiền, quyền tồn kho hoặc chính sách hậu mãi; thay vào đó, nó cung cấp cùng một căn cứ giá để các quyết định đó không mâu thuẫn với nhau.

## 17. Tài liệu tham khảo

Các nguồn dưới đây giúp đối chiếu cách một nền tảng biểu diễn phạm vi và kết quả giảm, không thay thế chính sách ORDER100, phương pháp phần dư hoặc cam kết hủy/trả đã chọn cho ca học tập.

1. [Shopify GraphQL Admin — DiscountAllocation](https://shopify.dev/docs/api/admin-graphql/latest/objects/DiscountAllocation): Tra sự khác nhau giữa ý định/quy tắc giảm và số giảm thực tế gắn từng dòng, cùng quan hệ về chương trình nguồn và tiền tệ.
2. [commercetools APIs — Cart Discounts](https://docs.commercetools.com/api/projects/cartDiscounts): Tra đích áp dụng, cách phân phối giảm tuyệt đối, thứ tự và các dạng giá trị giảm; dùng để đặt câu hỏi vì sao cùng tổng nhưng phân bổ dòng có thể khác.
3. [WooCommerce Documentation — Managing coupons](https://woocommerce.com/document/coupon-management/): Tra phân biệt giảm cố định cả giỏ với giảm theo sản phẩm, điều kiện sử dụng và ranh giới phí giao; kiểm tra chính sách thực tế thay vì coi mọi mã là cùng một cách chia.
