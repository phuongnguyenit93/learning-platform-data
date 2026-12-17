# Xử lý người nhận trả thiếu, trả thừa hoặc không có tiền lẻ

> **Trọng tâm bài học:** Phân tích cách xử lý chênh lệch tiền tại điểm giao và theo dõi khoản chưa giải quyết đến lúc bàn giao quỹ, thu bổ sung hoặc hoàn xong. **Nguyên tắc cốt lõi:** Tách nghĩa vụ COD khỏi tiền thực nhận/trả và kết quả giao hàng; chỉ thay đổi nghĩa vụ theo hướng dẫn có thẩm quyền, không sửa lịch sử để làm cân bảng kê.

## Mục tiêu học tập

- Phân biệt tiền người nhận đưa, tiền đã trả lại, tiền ròng, COD được phân bổ và khoản thiếu hoặc giữ thừa.
- Xác định điều kiện được hoàn tất lần giao khi trả thiếu, trả thừa, thiếu tiền lẻ hoặc đề nghị giao một phần.
- Thiết kế quy tắc liên kết nhật ký quét kiện, POD, giao dịch tiền và phê duyệt để truy được trách nhiệm qua các lần bàn giao.
- Tính số tiền mặt kỳ vọng bàn giao và giải thích vì sao nộp đủ tiền không có nghĩa đã hoàn xong tiền thừa.
- Viết tiêu chí nghiệm thu cho gửi lại giao dịch, dữ liệu đến sai thứ tự, mất kết nối và hoàn tiền không lặp.

## 1. Vấn đề nghiệp vụ: giao được hàng chưa chắc đã thu đúng tiền

Tại điểm giao, người nhận có thể đưa ít hơn số phải thu, đưa một tờ tiền lớn hơn số phải thu hoặc chờ nhân viên giao hàng trả lại tiền thừa. Nếu hệ thống chỉ có một nút “Giao thành công”, ba tình huống này dễ bị ghi nhận giống nhau dù nghĩa vụ tiền và trách nhiệm xử lý rất khác nhau.

Trong nghiệp vụ logistics, mục tiêu không phải là làm cho số tiền trên màn hình khớp bằng mọi giá. Mục tiêu là:

- Chỉ giao hàng và thu tiền trong phạm vi đã được người có thẩm quyền cho phép.
- Ghi đúng hàng đã bàn giao, tiền thực nhận, tiền đã trả lại và khoản còn phải xử lý.
- Không biến tiền trả thừa thành phí, doanh thu hoặc tiền thưởng khi chưa có căn cứ.
- Giữ được dấu vết từ lần giao đến bảng kê COD và lần nhân viên nộp tiền về đơn vị vận chuyển.

Bài học dùng các quy tắc vận hành minh họa, không khẳng định mọi doanh nghiệp đều cho phép thu thiếu, nhận tiền thừa để hoàn sau hoặc hoạt động ngoại tuyến. Khi áp dụng, BA phải xác định rõ hợp đồng dịch vụ, chính sách tiền mặt và thẩm quyền của từng bên.

## 2. Xác định đúng đối tượng trước khi xử lý chênh lệch

| Đối tượng | Vai trò trong tình huống thu hộ | Nhầm lẫn cần tránh |
|---|---|---|
| Đơn hàng | Thỏa thuận mua bán và danh sách hàng của người bán | Người nhận nói được giảm giá không có nghĩa là đơn hàng đã được điều chỉnh hợp lệ |
| Kiện hàng | Đơn vị hàng hóa vật lý được đóng gói, quét mã, bàn giao | Quét một kiện không chứng minh đã giao hết hàng của đơn hoặc đã thu đủ COD |
| Vận đơn | Hồ sơ vận chuyển gắn với hàng, số phải thu và hướng dẫn giao nhận | Không mặc định mỗi kiện có một khoản COD độc lập để tự chia tiền |
| Lần giao | Một lần tiếp cận người nhận, có thời điểm, kết quả và bằng chứng riêng | Lần giao sau không được ghi đè sự kiện thu hoặc trả tiền của lần trước |
| Giao dịch thu/hoàn | Một sự kiện tiền cụ thể, có số tiền, phương thức, người xử lý và mã tham chiếu | Một vận đơn có thể có nhiều giao dịch nhưng không được cộng trùng cùng một giao dịch |
| Phiên bản nghĩa vụ COD | Số phải thu có hiệu lực sau các điều chỉnh được duyệt | Không được sửa số gốc chỉ để xóa khoản thiếu hoặc khoản thừa |

Một đơn có thể đi thành nhiều kiện; cách gắn kiện với vận đơn phụ thuộc mô hình dịch vụ. BA phải lấy quan hệ thực tế của doanh nghiệp thay vì suy từ số lượng nhãn mã vạch. Nếu được phép giao một phần, cần biết chính xác kiện nào được giao và khoản COD nào được phép thu cho phần đó.

### Dữ kiện minh họa xuyên suốt

Vận đơn `VD-610` thuộc đơn `DH-610`, gồm hai kiện `K-610-A` và `K-610-B`. Theo hướng dẫn đang có hiệu lực:

- Phải giao cả hai kiện trong cùng lần giao.
- COD phải thu là **482.000 đồng**, đã gồm các khoản được phép thu tại điểm giao; không thu thêm phí ngoài hướng dẫn.
- Chưa có quyền tự giảm COD, giao một phần hoặc để người nhận nợ.
- Lần giao đang xét là `LG-610-01`.

Các nhánh ví dụ sử dụng dữ kiện này là **các tình huống thay thế độc lập**, không phải những lần thu tiền liên tiếp để cộng dồn.

## 3. Phân biệt số tiền đưa, số tiền giữ và số tiền được phân bổ vào COD

Không nên dùng một ô “Tiền khách đưa” để đại diện đồng thời cho tiền thu hộ và tiền mặt nhân viên đang giữ.

| Ký hiệu nghiệp vụ | Ý nghĩa |
|---|---|
| `C` | COD phải thu theo phiên bản hướng dẫn hợp lệ đang áp dụng |
| `T` | Tổng tiền mặt đã thực sự nhận từ người nhận trong phạm vi đang xét |
| `R` | Tổng tiền mặt đã thực sự trả lại người nhận trong cùng phạm vi |
| `N` | Tiền mặt ròng đang giữ từ người nhận: `N = T - R` |
| `A` | Tiền đã được xác minh và phân bổ hợp lệ vào nghĩa vụ COD |
| `D` | Khoản còn thiếu: `D = max(C - A, 0)` |
| `E` | Khoản giữ thừa chưa hoàn hoặc chưa xử lý theo căn cứ hợp lệ |

Với một tình huống chỉ có tiền mặt, không có khoản thu khác và chưa có điều chỉnh nghĩa vụ, nếu `N >= 0` thì có thể xác định `A = min(N, C)` và `E = max(N - C, 0)`. Đây là cách phân bổ phục vụ vận hành minh họa, không phải toàn bộ bút toán kế toán. Khi có hoàn tiền, thu nhiều phương thức hoặc nghĩa vụ COD thay đổi, phải tính lại trên các giao dịch đã xác minh, tránh cộng một khoản vào hai nguồn.

**Ví dụ thu đủ và trả tiền thừa ngay:** người nhận đưa 500.000 đồng; nhân viên trả lại 18.000 đồng. Khi đó `T = 500.000`, `R = 18.000`, `N = A = 482.000`, `D = E = 0`.

**Ví dụ đã giữ tiền thừa nhưng chưa trả:** nhận 500.000 đồng, chưa trả lại đồng nào. Khi đó `N = 500.000`, `A = 482.000`, `E = 18.000`, `D = 0`. Việc đã đủ tiền phân bổ vào COD không làm nghĩa vụ hoàn 18.000 đồng biến mất. Nhánh này chỉ được sử dụng nếu quy trình cho phép giữ tiền thừa có kiểm soát và người nhận đã được thông báo, xác nhận theo quy định.

**Ví dụ thu thiếu:** nhận 450.000 đồng và chưa trả lại tiền. `A = 450.000`, `D = 32.000`, `E = 0`. Không được nhập `A = 482.000` chỉ vì hàng đã ra khỏi tay nhân viên.

Nếu một phương thức chuyển khoản được cho phép, chỉ ghi nhận khoản đã được xác minh bằng nguồn thanh toán được doanh nghiệp chấp nhận. Ảnh chụp màn hình của người nhận hoặc lời báo “đã chuyển” chưa đủ để tự coi là tiền đã nhận. Tiền mặt và tiền chuyển khoản phải có tham chiếu riêng; cùng một khoản không xuất hiện ở cả hai cột của bảng kê.

## 4. Luồng quyết định tại điểm giao

```mermaid
flowchart TD
    A["Kiểm tra vận đơn, kiện và COD có hiệu lực"] --> B["Xác nhận phương án trả tiền với người nhận"]
    B --> C{"Có thể thu đúng và trả đủ tiền thừa ngay?"}
    C -->|Có| D["Kiểm đếm và ghi giao dịch thực tế"]
    D --> E["Hoàn tất giao hàng theo điều kiện dịch vụ"]
    C -->|Không| F["Phân loại thiếu tiền, trả thừa hoặc thiếu tiền lẻ"]
    F --> G{"Có phương án thay thế được phép?"}
    G -->|Có| H["Xác minh thanh toán hoặc phê duyệt ngoại lệ"]
    H --> I{"Đã đáp ứng điều kiện giao?"}
    I -->|Có| D
    I -->|Chưa| J["Ghi kết quả lần giao và tình trạng tiền, hàng thực tế"]
    G -->|Không| J
    J --> K["Chuyển xử lý hoặc hẹn giao lại theo quy trình"]
```

Trình tự này là một mô hình kiểm soát minh họa. Dịch vụ có thể có quy trình đồng kiểm hoặc bàn giao khác, nhưng hệ thống vẫn phải giữ riêng sự thật về hàng, tiền và phê duyệt. Không ghi “chưa giao” nếu hàng thực tế đã được người nhận giữ, và cũng không ghi “thu đủ” khi chưa có chứng cứ thu đủ.

### Trước khi nhận tiền

Nhân viên cần xem được số phải thu, phiên bản hướng dẫn, phạm vi kiện phải giao, phương thức được chấp nhận và kênh xin xử lý ngoại lệ. Khi có tranh luận về giá hàng, nhân viên không tự thương lượng giảm giá thay người bán.

### Khi phát sinh chênh lệch

Ghi loại tình huống và số tiền cụ thể. Thử các phương án hợp lệ như người nhận chuẩn bị đúng tiền, đổi mệnh giá an toàn hoặc dùng phương thức thanh toán đã được doanh nghiệp cho phép. Không yêu cầu chuyển tiền vào tài khoản cá nhân ngoài quy trình và không gợi ý khoản phí không có trong hướng dẫn.

### Trước khi kết thúc lần giao

Xác nhận ba kết quả độc lập:

1. Hàng nào đã được bàn giao hoặc vẫn do ai giữ?
2. Tiền nào đã thực nhận, trả lại hoặc đang chờ xác minh?
3. Điều kiện nào chưa hoàn thành và ai chịu trách nhiệm bước tiếp theo?

## 5. Người nhận trả thiếu

### 5.1. Thiếu tiền nhưng chưa bàn giao hàng

Với `VD-610`, người nhận chỉ có 450.000 đồng. Vì chưa có quyền thu thiếu, nhân viên không được tự giảm COD xuống 450.000 đồng hoặc giao hai kiện và đánh dấu đủ tiền.

Các kết quả có thể được quy trình cho phép:

- Người nhận bổ sung 32.000 đồng bằng phương thức hợp lệ, tổng tiền được xác minh đủ 482.000 đồng rồi hoàn tất giao.
- Tạm dừng để điều phối tiếp nhận yêu cầu điều chỉnh từ bên có thẩm quyền; trong lúc chờ, giữ đúng trạng thái hàng và tiền thực tế.
- Không hoàn tất lần giao, trả lại tiền đã nhận nếu quy trình yêu cầu và hẹn lại hoặc chuyển xử lý theo dịch vụ.

Nếu đã nhận 450.000 đồng rồi trả lại toàn bộ khi không giao được, phải lưu cả sự kiện nhận và sự kiện trả, kèm bằng chứng phù hợp. Kết quả ròng là 0 đồng, nhưng lịch sử không phải là “không có giao dịch”. Việc trả lại tiền khi giao chưa thành công cần diễn ra theo quy trình để tránh trường hợp vừa trả tiền mặt vừa thực hiện thêm một lệnh hoàn khác.

### 5.2. Người nhận viện dẫn giảm giá hoặc giao một phần

“Shop đồng ý bớt tiền” là một yêu cầu cần xác minh, chưa phải căn cứ điều chỉnh. Điều chỉnh chỉ có hiệu lực khi đến từ nguồn được chấp nhận, gắn đúng vận đơn, nêu số tiền mới, phạm vi hàng được giao và người phê duyệt. Phải giữ được số cũ cùng lý do thay đổi.

Giả sử xuất hiện hướng dẫn được xác minh cho phép chỉ giao `K-610-A`, giữ `K-610-B` để xử lý hoàn và thay COD của phần giao thành **300.000 đồng**. Khi đó:

- Chỉ áp dụng sau khi xác định hướng dẫn này thực sự có hiệu lực cho lần giao.
- Thu đủ 300.000 đồng là đủ theo nghĩa vụ đã điều chỉnh, không phải “thu thiếu 182.000 đồng”.
- Lưu bằng chứng bàn giao riêng cho `K-610-A` và trách nhiệm giữ `K-610-B`.
- Không lấy tỷ lệ một trong hai kiện để suy ra phải thu 241.000 đồng.

Việc tách, thay thế hay tiếp tục sử dụng vận đơn tùy quy trình thực tế; BA không nên gắn cứng một giải pháp khi chưa biết mô hình quản lý hàng của doanh nghiệp.

### 5.3. Hàng đã giao nhưng phát hiện thiếu tiền

Nếu hàng thực tế đã bàn giao mà sau đó mới thấy thiếu 32.000 đồng, đây là ngoại lệ cần xử lý, không phải lý do sửa bằng chứng giao hàng thành chưa giao.

Hệ thống cần giữ:

- Kết quả giao và bằng chứng đúng thực tế.
- Số đã thu 450.000 đồng, số thiếu 32.000 đồng.
- Thời điểm phát hiện, người báo, thông tin kiểm đếm và người tiếp nhận xử lý.
- Phương án được duyệt: liên hệ thu bổ sung qua kênh được phép, xác minh sai số hoặc điều chỉnh có căn cứ.

Không tự quy khoản thiếu thành nợ cá nhân của nhân viên chỉ vì họ là người thực hiện lần giao. Việc xác định trách nhiệm cần căn cứ sự kiện và quy trình xử lý được duyệt. Nếu được thu bổ sung, tạo giao dịch mới liên kết ngoại lệ ban đầu; không sửa giao dịch 450.000 đồng thành 482.000 đồng.

## 6. Người nhận trả thừa

Cần phân biệt **đưa mệnh giá lớn để chờ tiền trả lại** và **đã phát sinh số tiền giữ thừa sau khi kết thúc giao dịch**.

### 6.1. Trả lại ngay tại điểm giao

Với 500.000 đồng nhận vào và 18.000 đồng trả ra, số COD ròng là 482.000 đồng. Bằng chứng phù hợp có thể là biên nhận điện tử thể hiện số nhận, số trả và số COD, kết hợp xác nhận của người nhận theo chính sách. Không cần đưa hình ảnh tờ tiền vào mọi hồ sơ nếu điều đó không phục vụ kiểm soát.

Nhân viên phải thực sự trả tiền rồi mới xác nhận đã trả. Một ô “đã trả tiền thừa” được điền sẵn sẽ tạo chứng cứ sai nếu lúc đó nhân viên chưa có tiền lẻ.

### 6.2. Phát hiện giữ thừa sau khi rời điểm giao

Ví dụ đã ghi nhận và thực giữ 500.000 đồng, chưa trả 18.000 đồng. Quy trình xử lý cần trả lời:

1. Ai xác minh số giữ thừa và mở hồ sơ xử lý?
2. Tiền thừa đang do nhân viên giữ hay đã nộp về quỹ?
3. Ai phê duyệt cách hoàn và xác minh đúng người nhận hoàn?
4. Hoàn bằng tiền mặt hay kênh chuyển tiền được phép, bằng chứng nào chứng minh hoàn xong?
5. Khi quá hạn xử lý, ai nhận cảnh báo và liên hệ người nhận qua kênh được phép?

Khoản 18.000 đồng phải được theo dõi riêng, không tự chuyển thành phí vận chuyển, tiền thưởng hay bù cho vận đơn khác. Khi hoàn, lưu giao dịch hoàn liên kết khoản giữ thừa, mã tham chiếu, thời điểm và người thực hiện. Chỉ đóng ngoại lệ khi có bằng chứng hoàn thành hoặc quyết định xử lý hợp lệ khác theo chính sách đã được xác minh.

Không lấy chữ ký nhận hàng làm bằng chứng mặc định rằng người nhận đã nhận lại tiền thừa. Hai nội dung này cần được phân biệt trong biểu mẫu hoặc nội dung xác nhận.

## 7. Không có tiền lẻ: thiếu khả năng trả lại không phải thiếu nghĩa vụ thu

Giả sử COD là 482.000 đồng, người nhận đưa 500.000 đồng, nhân viên chỉ có thể trả 10.000 đồng. Chênh lệch chưa trả là **8.000 đồng**, không phải phí phát sinh và không được làm tròn COD thành 490.000 đồng.

| Phương án | Điều kiện để sử dụng | Kết quả cần ghi |
|---|---|---|
| Người nhận đưa đúng tiền | Hai bên kiểm đếm lại, không giữ thừa phần đã trao trước đó | Số tiền nhận và trả thực tế, ròng 482.000 đồng |
| Đổi mệnh giá tại điểm giao | An toàn, không làm mất kiểm soát hàng và tiền, phù hợp quy trình | Không tạo thêm khoản thu hộ giả chỉ vì đổi tờ tiền |
| Chuyển sang phương thức thanh toán được phép | Xác minh thành công, xử lý rõ tiền mặt đã nhận trước đó | Giao dịch theo từng phương thức và tiền mặt đã trả lại |
| Hoàn tiền thừa qua kênh được phép | Chính sách cho phép, xác minh đúng bên nhận và hoàn đúng số | COD và khoản hoàn được liên kết, không thu hai lần |
| Giữ thừa để hoàn sau | Chỉ khi có quy trình rõ, thẩm quyền phù hợp và xác nhận theo quy định | Khoản giữ thừa, người đang giữ, hạn xử lý và bằng chứng phải bổ sung |
| Chưa thể giải quyết | Không có phương án hợp lệ hoặc chưa xác minh được tiền | Kết quả lần giao chưa hoàn tất cùng trạng thái hàng và tiền thực tế |

Nếu đã trả 10.000 đồng từ 500.000 đồng nhận vào, nhân viên đang giữ ròng 490.000 đồng. Trong đó 482.000 đồng được phân bổ vào COD và 8.000 đồng là khoản giữ thừa cần xử lý. Không được ghi đã trả 18.000 đồng để bảng kê đẹp hơn.

Nếu chính sách không cho phép giữ thừa để hoàn sau, đây không phải phương án nhân viên được tự quyết. Cũng không mặc định “khách không cần tiền thừa” là sự cho phép ghi tăng COD. Bất kỳ khoản tặng riêng nào, nếu doanh nghiệp cho phép, phải được xử lý theo quy trình riêng, không lẫn với tiền người bán được nhận.

## 8. Trạng thái hàng, tiền và xử lý ngoại lệ

Một trạng thái tổng hợp duy nhất sẽ che khuất ít nhất một phần sự thật. BA nên mô tả tối thiểu ba trục trạng thái, dù cách triển khai màn hình có thể khác nhau.

| Trục | Các trạng thái minh họa | Căn cứ chuyển trạng thái |
|---|---|---|
| Hàng/lần giao | Đang giao; chưa giao được; đã giao đủ; đã giao một phần được phép | Nhật ký quét kiện, xác nhận bàn giao, POD và hướng dẫn có hiệu lực |
| Thu hộ | Chưa thu; chờ xác minh; đã thu một phần; đã thu đủ | Các giao dịch tiền được xác minh và nghĩa vụ COD hiện hành |
| Ngoại lệ tiền | Không có; thiếu tiền; giữ thừa chờ hoàn; đang xác minh; đã xử lý | Chênh lệch, hồ sơ xử lý, phê duyệt và bằng chứng kết thúc |

Cần thêm thông tin nộp tiền như “nhân viên đang giữ”, “đã bàn giao quỹ chờ đối chiếu” hoặc “đã đối chiếu”, nhưng không thay nó cho trạng thái thu tiền tại điểm giao. “Đã thu đủ” không đồng nghĩa “đã nộp đủ”, càng không đồng nghĩa “người bán đã được thanh toán”.

### Các ràng buộc chuyển trạng thái cần chốt

- Quét đủ hai kiện không tự động chuyển thu hộ sang “đã thu đủ”.
- Xác nhận đã nhận tiền không tự tạo POD cho hàng.
- Không cho kết thúc giao theo luồng thông thường khi COD còn thiếu và chưa có ngoại lệ được duyệt.
- Nếu bằng chứng xác nhận hàng đã giao dù thiếu tiền, ghi đúng sự kiện và mở ngoại lệ thay vì buộc người dùng khai sai kết quả.
- Không cho đóng hồ sơ giữ thừa chỉ vì đã đủ COD hoặc đã nộp tiền về quỹ.
- Đổi COD phải có tham chiếu điều chỉnh và lịch sử; không ghi đè để làm biến mất chênh lệch.
- Giao lại phải xét số đã thu hợp lệ và số đã hoàn của các lần trước để không thu lại toàn bộ một cách máy móc.

## 9. Dữ liệu và bằng chứng để truy được trách nhiệm

### 9.1. Bộ thông tin tối thiểu cho giao dịch tiền

| Nhóm | Nội dung cần giữ | Giá trị vận hành |
|---|---|---|
| Liên kết | Mã vận đơn, đơn, lần giao, giao dịch, các kiện liên quan | Không gắn khoản tiền vào nhầm lần giao hoặc nhầm nhóm hàng |
| Căn cứ thu | COD gốc, COD có hiệu lực, phiên bản và mã phê duyệt điều chỉnh | Giải thích được vì sao số phải thu thay đổi |
| Dòng tiền | Tiền thực nhận, thực trả, tiền ròng, loại giao dịch, phương thức | Phân biệt thu hộ với tiền giữ thừa và tiền hoàn |
| Xác minh | Mã tham chiếu thanh toán, kết quả xác minh, bằng chứng nhận/trả tiền | Không dùng yêu cầu thanh toán như tiền đã nhận |
| Thực hiện | Người xử lý, thời điểm phát sinh, thời điểm hệ thống nhận | Điều tra cập nhật muộn, bàn giao ca và mất kết nối |
| Ngoại lệ | Lý do, số chênh lệch, người đang xử lý, hạn và kết quả xử lý | Tránh khoản thừa hoặc thiếu không có người theo dõi |
| Dấu vết sửa | Sự kiện gốc, sự kiện đảo/điều chỉnh, người duyệt và lý do | Sửa sai mà không xóa lịch sử |

Dữ liệu nhạy cảm chỉ nên thu ở mức cần thiết, với quyền truy cập phù hợp. Không đưa toàn bộ thông tin tài khoản người nhận hoặc dữ liệu thanh toán không cần thiết vào nhật ký quét công khai cho mọi vai trò.

### 9.2. Ba nguồn bằng chứng không thay thế nhau

- **Nhật ký quét mã** cho thấy kiện được xử lý ở đâu, lúc nào và bởi ai. Quét mã không chứng minh tiền đã đi vào quỹ.
- **POD, bằng chứng giao hàng**, cho thấy hàng nào được bàn giao và xác nhận theo phương thức nào. Nội dung ký nhận phải đủ rõ nếu kèm xác nhận tiền; không suy diễn từ chữ ký nhận hàng.
- **Bảng kê COD và biên bản bàn giao tiền** cho thấy số phải nộp, số thực nhận, khoản thừa/thiếu và người nhận trách nhiệm giữ tiền ở bước kế tiếp. Bảng kê không tự chứng minh người nhận đã được hoàn tiền.

Một ngoại lệ chỉ có thể truy nguyên khi ba nguồn này gắn được với cùng vận đơn, lần giao và các giao dịch liên quan.

## 10. Quét trùng, cập nhật sai thứ tự và mất kết nối

### 10.1. Quét trùng hoặc gửi lại xác nhận thu

Thiết bị có thể gửi lại cùng sự kiện vì người dùng bấm nhiều lần hoặc chưa nhận được phản hồi. Cùng một giao dịch thu 482.000 đồng được gửi lại không được cộng thành 964.000 đồng.

Quy tắc nghiệp vụ là mỗi giao dịch có một định danh ổn định; các lần gửi lại chỉ cập nhật tình trạng tiếp nhận, không tạo dòng tiền mới. Tuy nhiên, không được chặn mọi giao dịch thứ hai của cùng vận đơn: thu bổ sung 32.000 đồng sau lần thu 450.000 đồng là một giao dịch khác, có căn cứ và tham chiếu riêng.

### 10.2. Cập nhật đến sai thứ tự

POD có thể đến máy chủ trước giao dịch thu. Trong thời gian chưa đủ dữ kiện, giao diện cần thể hiện “đã nhận bằng chứng giao hàng, tiền chờ xác minh” thay vì tự suy ra đã thu đủ. Ngược lại, giao dịch tiền đến trước không cho phép tự xác nhận đã giao hàng.

Nếu hướng dẫn giảm COD đến sau dữ liệu thu, cần so sánh thời điểm có hiệu lực, phạm vi phê duyệt và thời điểm hành động thực tế. Không áp dụng máy móc bản cập nhật nhận sau như thể nó đã có hiệu lực từ đầu. Trường hợp không xác định được trình tự phải chuyển xác minh thay vì tự ghi lịch sử mới.

### 10.3. Mất kết nối tại điểm giao

BA phải chốt nhân viên có được nhận tiền, giao hàng hoặc xác nhận điều chỉnh khi ngoại tuyến hay không. Nếu được phép, cần giới hạn rõ và lưu được:

- Hướng dẫn COD mà nhân viên đã nhìn thấy cùng phiên bản của nó.
- Sự kiện thu, trả, quét kiện và bằng chứng giao ở thời điểm phát sinh.
- Định danh giao dịch để đồng bộ lại không nhân đôi tiền.
- Dấu hiệu “chờ đồng bộ/chờ xác minh”, không hiển thị như hệ thống trung tâm đã duyệt.

Nếu chưa xác minh được thanh toán chuyển khoản và không có phương án ngoại tuyến được phê duyệt, không coi lời hứa thanh toán là tiền đã nhận. Nếu hai thiết bị tạo dữ liệu mâu thuẫn, giữ cả dấu vết và giao người có thẩm quyền xác minh. Không chọn một bản rồi xóa bản còn lại chỉ để đóng tuyến.

## 11. Bàn giao tiền cuối tuyến và đối chiếu COD

### 11.1. Bảng kê phải giải thích được tiền mặt nhân viên đang giữ

Với nhánh nhận 500.000 đồng, trả lại 10.000 đồng của `VD-610`, bảng kê cuối tuyến phải tách:

| Khoản | Số tiền |
|---|---:|
| Tiền mặt đã nhận | 500.000 đồng |
| Tiền mặt đã trả lại tại điểm giao | 10.000 đồng |
| Tiền mặt ròng còn giữ từ vận đơn | 490.000 đồng |
| Trong đó phân bổ vào COD | 482.000 đồng |
| Trong đó giữ thừa chờ hoàn | 8.000 đồng |

Nếu nhân viên nộp đủ 490.000 đồng về quỹ, người giữ tiền đổi từ nhân viên sang quỹ, nhưng nghĩa vụ hoàn 8.000 đồng vẫn mở. Cần lưu người giao, người nhận, thời điểm và tham chiếu biên bản. Không buộc nhân viên giữ riêng khoản thừa ngoài sổ để bảng kê COD chỉ còn 482.000 đồng.

Nếu quỹ thực đếm chỉ được 482.000 đồng trong khi kỳ vọng nhận 490.000 đồng, phải mở chênh lệch bàn giao 8.000 đồng và xác minh. Khoản này không tự đồng nghĩa đã hoàn cho người nhận. Cũng không được cộng thành một nghĩa vụ hoàn mới: nghĩa vụ hoàn 8.000 đồng ban đầu vẫn chỉ là một khoản.

### 11.2. Đối chiếu theo cùng phạm vi và thời điểm

Khi đối chiếu, cần cố định tuyến/ca, thời điểm chốt, phương thức tiền, các giao dịch đã xác minh và các khoản chưa đồng bộ. Không so tiền mặt thực đếm với tổng bao gồm cả chuyển khoản để kết luận thiếu quỹ.

Một biểu thức kiểm soát tiền mặt ở mức tuyến là:

```text
Tiền mặt kỳ vọng bàn giao cuối tuyến
= quỹ tiền lẻ đầu tuyến đã nhận có biên bản
+ tiền mặt thực nhận trong tuyến
- tiền mặt thực trả lại/hoàn trong tuyến
- tiền mặt đã bàn giao giữa tuyến có chứng từ
+/- các dịch chuyển tiền mặt khác đã được duyệt và ghi nhận
```

Biểu thức này theo dõi tiền mặt thực, không phải số phải trả cho người bán. Quỹ tiền lẻ đầu tuyến không phải COD; khoản chuyển khoản đã xác minh không nằm trong tiền mặt thực đếm. Mọi dịch chuyển khác phải có căn cứ, không dùng một dòng “điều chỉnh” không giải thích được để cân quỹ.

BA cần xác định ai được chốt bảng kê, ai xác minh chênh lệch, ai phê duyệt hoàn và ai có quyền đóng hồ sơ. Việc đóng một ca làm việc không được tự đóng tất cả khoản thiếu hoặc khoản giữ thừa của ca đó.

## 12. Tiêu chí nghiệm thu theo tình huống

Các tiêu chí dưới đây áp dụng cho mô hình minh họa; doanh nghiệp cần thay bằng chính sách đã được xác nhận trước khi triển khai.

### TC01 — Thu đủ bằng tiền mặt, trả tiền thừa ngay

**Cho trước:** `VD-610` phải thu 482.000 đồng; người nhận đưa 500.000 đồng; nhân viên thực trả 18.000 đồng.

**Khi:** xác nhận thu và hoàn tất giao cả hai kiện với bằng chứng hợp lệ.

**Thì:** COD đã thu là 482.000 đồng; tiền ròng là 482.000 đồng; không có khoản giữ thừa; bảng kê vẫn lưu đủ số nhận 500.000 đồng và số trả 18.000 đồng.

### TC02 — Thiếu tiền, chưa có quyền ngoại lệ

**Cho trước:** chỉ nhận 450.000 đồng, chưa giao hàng, chưa có điều chỉnh COD.

**Khi:** nhân viên chọn hoàn tất theo luồng giao đủ thông thường.

**Thì:** hệ thống không chấp nhận kết quả thu đủ; hiển thị thiếu 32.000 đồng và các bước xử lý được phép. Nếu đã nhận tiền thì khoản nhận phải được ghi đúng, không biến mất khi đổi kết quả lần giao.

### TC03 — Giao một phần có điều chỉnh được duyệt

**Cho trước:** hướng dẫn có hiệu lực cho phép giao `K-610-A`, giữ `K-610-B` và COD mới 300.000 đồng.

**Khi:** đã thu 300.000 đồng và xác nhận giao đúng kiện được phép.

**Thì:** thu đủ theo nghĩa vụ mới; lưu số gốc, số mới, phê duyệt và tình trạng từng kiện; không phát sinh khoản thiếu 182.000 đồng do so với số cũ.

### TC04 — Không có đủ tiền lẻ

**Cho trước:** nhận 500.000 đồng, mới trả được 10.000 đồng; quy trình cho phép giữ thừa để hoàn sau và đã đủ xác nhận cần thiết.

**Khi:** hoàn tất ghi nhận giao dịch.

**Thì:** tiền mặt ròng 490.000 đồng, COD 482.000 đồng, khoản giữ thừa 8.000 đồng; hồ sơ có người xử lý và hạn hoàn. Nếu chính sách không cho phép, phương án hoàn sau không được dùng để vượt điều kiện giao.

### TC05 — Gửi lại cùng giao dịch

**Cho trước:** giao dịch thu đủ 482.000 đồng đã được tiếp nhận.

**Khi:** thiết bị gửi lại đúng định danh giao dịch đó hai lần.

**Thì:** chỉ có một khoản thu 482.000 đồng trong tổng và bảng kê; các lượt gửi lại không tạo thêm khoản phải nộp.

### TC06 — POD đến trước dữ liệu tiền

**Cho trước:** máy chủ đã nhận POD nhưng chưa nhận bằng chứng thu.

**Khi:** nhân viên điều phối xem vận đơn.

**Thì:** nhìn được kết quả hàng cùng trạng thái tiền chưa xác minh, không tự hiển thị thu đủ. Khi giao dịch đến sau, trạng thái được tính lại mà không tạo thêm lần giao giả.

### TC07 — Đồng bộ lại sau mất kết nối

**Cho trước:** chính sách cho phép thao tác ngoại tuyến trong phạm vi xác định, thiết bị lưu một giao dịch nhận 500.000 đồng và trả 18.000 đồng.

**Khi:** thiết bị có mạng và thử đồng bộ nhiều lần.

**Thì:** giữ được thời điểm phát sinh, thời điểm tiếp nhận và phiên bản hướng dẫn; tổng COD chỉ tăng một lần 482.000 đồng. Mâu thuẫn với dữ liệu trung tâm được đưa vào xác minh, không âm thầm xóa lịch sử.

### TC08 — Nộp tiền không làm mất khoản hoàn

**Cho trước:** COD 482.000 đồng và giữ thừa 8.000 đồng đã được ghi nhận; quỹ thực nhận đủ 490.000 đồng từ nhân viên.

**Khi:** chốt biên bản bàn giao.

**Thì:** trách nhiệm giữ tiền được chuyển có dấu vết; khoản hoàn 8.000 đồng vẫn mở, chưa được coi là người nhận đã nhận lại tiền.

### TC09 — Đã giao thực tế nhưng thu thiếu

**Cho trước:** có bằng chứng giao cả hai kiện và chỉ thu 450.000 đồng.

**Khi:** phát hiện chênh lệch.

**Thì:** hệ thống giữ nguyên sự thật giao hàng, mở ngoại lệ thiếu 32.000 đồng; không tự tăng số tiền thu và không tự quy nợ cá nhân. Khoản bổ sung sau đó, nếu được phép, là giao dịch mới liên kết hồ sơ này.

### TC10 — Hoàn tiền thừa không lặp

**Cho trước:** khoản giữ thừa 18.000 đồng có một giao dịch hoàn đã được xác minh thành công.

**Khi:** yêu cầu hoàn lại cùng hồ sơ được gửi lại hoặc người dùng bấm xác nhận lần nữa.

**Thì:** không phát sinh thêm lệnh hoàn cho cùng phần tiền đã hoàn; trạng thái và bằng chứng hoàn đã có vẫn truy được. Nếu chỉ mới tạo yêu cầu hoàn mà chưa có kết quả, không được hiển thị như đã hoàn xong.

## Sản phẩm mẫu — Hồ sơ xử lý thiếu tiền lẻ từ điểm giao đến hoàn xong

### Bối cảnh và đầu vào

Đây là **một nhánh độc lập** của `VD-610`, không cộng với các nhánh khác trong bài. `DH-610` gồm `K-610-A`, `K-610-B`; lần giao `LG-610-01` phải giao đủ hai kiện, COD phiên bản `V1` là 482.000 đồng. Người nhận đưa 500.000 đồng gồm hai tờ 200.000, một tờ 50.000, hai tờ 20.000 và một tờ 10.000 đồng. Không có mệnh giá nhỏ hơn hoặc quỹ tiền lẻ khác nên nhân viên chỉ có thể trả ngay 10.000 đồng từ số vừa nhận. Không có quỹ đầu tuyến hoặc chuyển dịch khác trong phạm vi tính của hồ sơ này.

Giả định riêng của nhánh: trước khi hoàn tất giao, đơn vị đã xác minh phê duyệt `PD-610-01` cho phép giữ thừa 8.000 đồng để hoàn sau, không thay đổi COD hoặc quyền giao một phần. Người nhận xác nhận rõ số đã trả và số còn được hoàn; hồ sơ ghi người phụ trách `NV-XL-01` và hạn xử lý cụ thể theo chính sách. Không có phê duyệt và xác nhận này thì không được chọn luồng giữ thừa để vượt điều kiện giao.

Trong lịch minh họa, giao hàng diễn ra lúc 09:00 ngày làm việc D; chính sách giả định đã duyệt yêu cầu hoàn trước 17:00 ngày làm việc kế tiếp D+1. Hồ sơ thực tế bên dưới hoàn lúc 10:00 ngày D+1, đúng hạn; đây không phải thời hạn mặc định của mọi dịch vụ COD.

### Sản phẩm đầu ra: bộ quy tắc và hồ sơ đã hoàn tất

| Bước / mã liên kết | Quy tắc kiểm soát và bằng chứng | Kết quả nghiệp vụ sau bước |
|---|---|---|
| 1. Kiểm tra `V1`, `PD-610-01` | Xác minh đúng vận đơn, lần giao, phạm vi hai kiện và quyền giữ thừa; không nhận lời giảm giá của người nhận làm căn cứ | COD vẫn 482.000 đồng; chưa tự ghi hàng đã giao hoặc tiền đã nhận |
| 2. Nhận tiền `THU-610-01`, trả tiền `TRA-610-01` | Ghi thực nhận 500.000 đồng, thực trả 10.000 đồng; biên nhận nêu riêng 8.000 đồng còn phải hoàn, gắn xác nhận người nhận | Nhân viên giữ 490.000 đồng; phân bổ COD 482.000 đồng; ngoại lệ `CL-610-01` giữ thừa 8.000 đồng đang mở |
| 3. Bàn giao hàng, `POD-610-01` | Hai nhật ký quét gắn đúng hai kiện và `LG-610-01`; POD xác nhận nhận đủ hàng. Xác nhận tiền được ghi rõ riêng, không suy từ chữ ký nhận hàng | Đã giao đủ hai kiện, đã thu đủ COD; nghĩa vụ hoàn 8.000 đồng chưa kết thúc |
| 4. Nộp quỹ, `BG-610-01` | Bảng kê tách COD 482.000 đồng và giữ thừa 8.000 đồng; quỹ thực đếm và ký nhận 490.000 đồng | Người giữ 490.000 đồng đổi từ nhân viên sang quỹ; `CL-610-01` vẫn mở, có người tiếp nhận xử lý |
| 5. Hoàn tiền mặt, `HOAN-610-01` | Giả định người nhận đến điểm chi được phép, được xác minh theo quy trình và thực nhận 8.000 đồng từ quỹ; lưu chứng từ chi, xác nhận nhận tiền và liên kết `CL-610-01` | Quỹ còn 482.000 đồng thuộc phạm vi hồ sơ; người nhận được trả tổng 18.000 đồng; đóng ngoại lệ sau khi xác minh hoàn thành |
| 6. Chốt đối chiếu | Đối chiếu `THU-610-01`, `TRA-610-01`, `BG-610-01`, `HOAN-610-01`, POD và hai nhật ký quét; không tính nộp quỹ là lần thu khách mới | Tiền nhận 500.000 đồng, tổng trả/hoàn 18.000 đồng, ròng 482.000 đồng; COD 482.000 đồng; thiếu 0 đồng, giữ thừa 0 đồng |

Hồ sơ hoàn chỉnh còn giữ phiên bản hướng dẫn, người thực hiện từng bước, thời điểm phát sinh và tiếp nhận, mã bằng chứng, người phụ trách và hạn thực tế của ngoại lệ. Hạn phải được hệ thống lưu bằng mốc cụ thể lúc mở hồ sơ theo chính sách được cấu hình; không thay bằng một ghi chú chung “sẽ hoàn sau”. Các mã trên là dữ liệu minh họa, không phải chứng từ thực tế hay căn cứ tự cho phép chi tiền.

**Ba điểm phân tích thiết kế:**

1. **Giữ thừa không thay đổi giá trị COD.** `PD-610-01` chỉ phê duyệt phương án xử lý 8.000 đồng; nếu sửa COD lên 490.000 đồng, bảng kê sẽ làm sai khoản người bán được nhận và che mất nghĩa vụ hoàn.
2. **Nộp tiền là đổi người giữ, không phải thu hoặc hoàn mới.** `BG-610-01` nối hai bên bàn giao, nhờ đó không cộng thu thành 980.000 đồng và vẫn chỉ ra ai đang giữ 8.000 đồng cần hoàn.
3. **Đóng ngoại lệ dựa trên kết quả hoàn, không dựa trên yêu cầu.** Lệnh hoàn được duyệt chưa chứng minh tiền đã đến người nhận. Chỉ bằng chứng chi thực tế đã xác minh mới giảm khoản còn phải hoàn và cho đóng `CL-610-01`.

**Nhánh ngoại lệ và tiêu chí nghiệm thu:**

- **Gửi lại xác nhận hoàn:** Cho trước `HOAN-610-01` đã thành công với 8.000 đồng, khi thiết bị gửi lại cùng định danh, thì tổng hoàn vẫn 8.000 đồng, ngoại lệ vẫn đã đóng và không tạo phiếu chi thứ hai. Nếu một định danh mới xin hoàn tiếp cho cùng khoản đã hết số dư, phải chặn hoặc đưa xác minh, không chỉ kiểm tra trùng mã.
- **Chưa có bằng chứng chi:** Cho trước yêu cầu hoàn đã được duyệt nhưng quỹ chưa chi, khi xem `CL-610-01`, thì còn phải hoàn 8.000 đồng và vẫn hiện người xử lý, hạn xử lý; không hiển thị “đã hoàn”.
- **Lệch tiền bàn giao:** Nếu quỹ chỉ đếm 482.000 đồng tại bước 4, mở chênh lệch bàn giao 8.000 đồng, lưu số kỳ vọng và số thực nhận. Khoản phải hoàn cho người nhận vẫn là 8.000 đồng, không nhân đôi và không tự coi khoản hụt là đã hoàn.

## Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân và hệ quả thực tế | Cách sửa cụ thể |
|---|---|---|
| Nhận 450.000 đồng rồi sửa COD 482.000 đồng thành 450.000 đồng | Dùng sửa nghĩa vụ để cân số thu, làm mất khoản thiếu 32.000 đồng và thay quyền quyết định của bên có thẩm quyền | Giữ COD, ghi thực thu 450.000 đồng và khoản thiếu; chỉ cập nhật nghĩa vụ khi có điều chỉnh hợp lệ, lưu cả phiên bản cũ và mới |
| Đánh dấu “chưa giao” để né cảnh báo thiếu tiền dù POD xác nhận đã bàn giao hai kiện | Một trạng thái tổng hợp buộc người dùng khai sai sự thật, gây sai điều phối giao lại hoặc hoàn hàng | Giữ kết quả hàng đã giao, ghi tiền thiếu đúng số, mở ngoại lệ có người xử lý; không tự quy nợ nhân viên |
| Nhận 500.000 đồng, trả 10.000 đồng nhưng khai trả 18.000 đồng hoặc làm tròn COD lên 490.000 đồng | Che nghĩa vụ hoàn 8.000 đồng; tiền thực tế không khớp chứng từ hoặc làm tăng khoản thu không được phép | Sai: “thu COD 490.000”. Đúng: ròng 490.000, COD 482.000, giữ thừa 8.000; chỉ dùng luồng hoàn sau khi có đủ quyền và xác nhận |
| Chốt nộp quỹ 490.000 đồng là đóng luôn khoản hoàn 8.000 đồng | Nhầm đổi người giữ tiền với trả tiền cho người nhận; khách vẫn chưa nhận lại tiền dù hồ sơ đã đóng | Chuyển trách nhiệm giữ tiền theo biên bản, giữ ngoại lệ mở; chỉ đóng khi có bằng chứng hoàn hoặc quyết định xử lý hợp lệ |
| Cộng ba lần thu khi thiết bị gửi lại một định danh ba lần | Nhầm số lượt truyền với số giao dịch thực; tăng sai tiền phải nộp, dễ quy kết thiếu quỹ | Mỗi định danh thu chỉ tính một lần; thu bổ sung thật phải có mã mới và căn cứ. Với hoàn, còn kiểm tra số dư nghĩa vụ để chặn hoàn lặp bằng mã mới |
| Lấy POD hoặc ảnh “đã chuyển khoản” để tự ghi thu đủ khi mất mạng | Trộn bằng chứng giao hàng với nguồn xác minh tiền; tiền chưa được xác nhận đã bị đưa vào đối chiếu | Tách trạng thái hàng và tiền chờ xác minh; lưu phiên bản hướng dẫn, thời điểm và mã sự kiện để đồng bộ không nhân đôi |
| Cho nhận một trong hai kiện rồi tự chia đôi COD | Giá trị COD không nhất thiết phân bổ đều theo kiện; làm thiếu thu và sai trách nhiệm kiện còn lại | Xác minh quyền giao một phần, kiện cụ thể và COD được duyệt trước khi giao; lưu POD phần giao và người giữ phần chưa giao |
| So tiền mặt quỹ đếm với tổng thu gồm chuyển khoản hoặc quỹ tiền lẻ | Sai phạm vi so sánh tạo chênh lệch giả, hoặc bù trừ tiền thừa của vận đơn khác để cân | Chốt cùng ca, thời điểm, phương thức và trạng thái xác minh; tách quỹ tiền lẻ, COD, tiền giữ thừa, tiền nộp giữa tuyến có chứng từ |

## Bài thực hành

Mỗi ca dưới đây độc lập. Không cộng tiền giữa các ca. Giả định chỉ dùng tiền mặt, không có khoản thu khác và không có điều chỉnh COD trừ khi đề nêu.

1. **Ca A — Thu đủ, trả ngay:** COD 367.000 đồng. Người nhận đưa 400.000 đồng, nhân viên trả 33.000 đồng, hàng được giao đủ. Lập một dòng kết quả gồm tiền nhận, tiền trả, tiền ròng, tiền phân bổ COD, số thiếu và giữ thừa.
2. **Ca B — Thu thiếu, chưa giao:** COD 367.000 đồng. Người nhận đưa 350.000 đồng, chưa nhận hàng. Không có quyền thu thiếu. Tính số còn thiếu, nêu kết quả không được ghi nhận và cách giữ dấu vết khoản tiền nếu đã thực nhận.
3. **Ca C — Giữ thừa hợp lệ:** COD 367.000 đồng. Người nhận đưa 400.000 đồng; nhân viên chỉ trả 20.000 đồng. Quy trình cho phép giữ thừa và đã có đủ xác nhận để hoàn sau. Xác định tiền ròng, khoản giữ thừa và số phải bàn giao về quỹ, biết không có quỹ đầu tuyến hay chuyển dịch khác. Nêu trạng thái khoản hoàn sau khi quỹ nhận đủ tiền.
4. **Ca D — Gửi lại dữ liệu:** COD 367.000 đồng. Một giao dịch nhận đúng 367.000 đồng được gửi ba lần với cùng định danh; POD hợp lệ đến trước giao dịch tiền. Nêu kết quả hàng/tiền trong lúc chờ, số tiền cuối cùng của bảng kê và viết một tiêu chí nghiệm thu chống cộng trùng.
5. **Ca E — Thiết kế xử lý đề nghị giao một phần:** Đơn có hai kiện, COD ban đầu 367.000 đồng. Người nhận chỉ muốn lấy một kiện và đề nghị trả một nửa. Chưa có phân bổ COD hoặc hướng dẫn giao một phần, chưa thu tiền, chưa giao kiện. Lập quy tắc quyết định trước khi giao, liệt kê bằng chứng cần có nếu sau đó được duyệt và viết một tiêu chí nghiệm thu ngăn tự chia đôi COD. Không tự đặt số COD mới.

<details>
<summary>Đáp án gợi ý cho 5 bài thực hành</summary>

1. **Ca A:** nhận 400.000 đồng, trả 33.000 đồng, ròng 367.000 đồng; phân bổ COD 367.000 đồng; thiếu 0 đồng, giữ thừa 0 đồng. Lưu cả số nhận và số trả vì chỉ số ròng không giải thích được giao dịch trả tiền thừa tại điểm giao.
2. **Ca B:** thiếu 17.000 đồng. Không được ghi giao đủ theo luồng thông thường hoặc thu đủ vì nghĩa vụ chưa thay đổi và chưa có quyền ngoại lệ. Nếu đã thực nhận 350.000 đồng, phải ghi giao dịch và xử lý số đó theo quy trình, không bỏ qua vì chưa giao được hàng. Nếu trả lại, tạo sự kiện trả liên kết, không xóa lần nhận ban đầu.
3. **Ca C:** tiền ròng 380.000 đồng; phân bổ COD 367.000 đồng; giữ thừa 13.000 đồng. Nhân viên phải bàn giao 380.000 đồng và hồ sơ khoản hoàn 13.000 đồng. Khi quỹ nhận đủ, đổi người giữ tiền nhưng ngoại lệ hoàn vẫn mở vì nộp đủ không đồng nghĩa người nhận đã được hoàn tiền.
4. **Ca D:** lúc POD đến trước, phản ánh kết quả hàng theo POD và tiền chưa xác minh; sau khi tiếp nhận giao dịch chỉ ghi một khoản thu 367.000 đồng. Ba lượt truyền không phải ba lần người nhận trả tiền và POD không làm tăng tiền thu. Tiêu chí: **Cho trước** giao dịch có định danh đã được tiếp nhận, **khi** nhận thêm hai lượt cùng định danh, **thì** tổng thu và bảng kê vẫn 367.000 đồng, không tạo lần giao mới.
5. **Ca E:** chưa cho hoàn tất giao một phần; giữ nguyên COD 367.000 đồng và hàng chưa giao, chuyển xác minh theo kênh được phép. Chỉ tiếp tục khi nguồn có thẩm quyền xác nhận phạm vi kiện, COD được duyệt, phiên bản và hiệu lực cho lần giao. Khi được duyệt, lưu tham chiếu phê duyệt, giao dịch tiền, nhật ký quét/POD đúng kiện và người giữ kiện còn lại. Tiêu chí: **Cho trước** chưa có hướng dẫn giao một phần hoặc phân bổ COD, **khi** người nhận đề nghị lấy một kiện trả một nửa, **thì** không tự sinh COD mới hay xác nhận giao một phần; hiển thị bước xin xác minh. Không chia đôi tiền theo số kiện vì kiện không phải đơn vị giá trị COD mặc định.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao COD đã thu đủ chưa chứng minh nhân viên đã nộp đủ tiền hoặc người bán đã được thanh toán?
2. Đưa tờ 500.000 đồng cho COD 482.000 đồng có luôn tạo khoản giữ thừa cần hoàn sau không?
3. Vì sao chữ ký nhận hàng không mặc nhiên chứng minh đã trả tiền thừa?
4. Điều gì xảy ra với khoản thiếu nếu hướng dẫn giảm COD có hiệu lực và bằng chứng thu tiền đến máy chủ sai thứ tự?
5. Làm thế nào phân biệt giao dịch thu bổ sung hợp lệ với việc gửi lại giao dịch cũ?
6. Khi máy chủ nhận hai bản ghi ngoại tuyến mâu thuẫn, vì sao không nên tự chọn bản đến sau rồi xóa bản trước?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. Thu từ người nhận, nhân viên nộp quỹ và thanh toán cho người bán là ba bước khác nhau, có bên giữ tiền và bằng chứng riêng. Chỉ dấu vết của từng bước mới chứng minh hoàn thành bước đó; trạng thái thu đủ không được tự lan sang hai bước còn lại.
2. Không. Nếu thực trả ngay 18.000 đồng thì ròng 482.000 đồng, không còn giữ thừa. Nếu chưa trả hết mới theo dõi số dư chưa trả; chỉ được chọn hoàn sau khi quy trình cho phép và có đủ xác nhận, không coi mệnh giá lớn tự nó là phê duyệt giữ thừa.
3. Chữ ký nhận hàng xác nhận nội dung giao hàng đã nêu, không xác nhận một giao dịch tiền chưa được thể hiện. Phải có nội dung nhận/trả tiền rõ ràng và bằng chứng phù hợp để tránh đóng nhầm nghĩa vụ hoàn.
4. Không tính khoản thiếu chỉ từ bản cập nhật đến cuối cùng. Phải xác minh phiên bản, phạm vi, thời điểm có hiệu lực và hành động thực tế rồi tính theo nghĩa vụ hợp lệ. Chưa xác định được thì giữ chờ xác minh, bảo toàn số thu và lịch sử điều chỉnh; không tự hợp thức hóa hành động trước đó bằng bản giảm đến muộn.
5. Gửi lại giữ cùng định danh và cùng giao dịch gốc nên không cộng tiền mới. Thu bổ sung có định danh mới, khoản thực nhận mới đã xác minh và liên kết khoản thiếu ban đầu; chỉ khác mã nhưng không có khoản thực nhận mới thì chưa đủ căn cứ tăng tổng thu.
6. Thời điểm tiếp nhận không chứng minh sự kiện nào phản ánh đúng thực tế. Giữ cả dấu vết, thời điểm phát sinh, phiên bản hướng dẫn và bằng chứng để người có thẩm quyền xác minh, tránh xóa mất chứng cứ thu/hoàn hoặc tính tiền hai lần.

</details>

## 13. Điểm cần chốt trong đặc tả logistics

Trước khi chốt yêu cầu cho chức năng thu hộ tại điểm giao, BA cần có câu trả lời rõ cho các câu hỏi sau:

1. Số COD đang hiển thị gồm những khoản nào, ai có quyền thay đổi và hướng dẫn có hiệu lực từ khi nào?
2. Khi thiếu tiền, hàng và tiền đã nhận được giữ ở đâu; có được giao ngoại lệ hay phải dừng?
3. Ai được phép cho giao một phần và số phải thu của phần đó được xác định bằng căn cứ nào?
4. Nhân viên có quỹ tiền lẻ không, giao nhận quỹ được ghi nhận và đối chiếu thế nào?
5. Có được giữ tiền thừa để hoàn sau không; ai chịu trách nhiệm, hạn bao lâu và bằng chứng kết thúc là gì?
6. Phương thức thanh toán thay thế nào được chấp nhận và nguồn nào xác minh tiền đã vào?
7. Quét trùng, gửi lại và dữ liệu đến muộn có thể làm cộng tiền hai lần hoặc suy sai kết quả giao không?
8. Khi ngoại tuyến, hành động nào được phép; xung đột được giữ và phân công xác minh thế nào?
9. Bảng kê có tách tiền mặt, chuyển khoản, quỹ tiền lẻ, COD và tiền giữ thừa không?
10. Khi đổi người giữ tiền, hệ thống có giữ nguyên nghĩa vụ hoàn, khoản thiếu và trách nhiệm xử lý tiếp theo không?

Quy tắc cốt lõi là giữ riêng **nghĩa vụ phải thu**, **hàng thực tế đã giao**, **tiền thực tế đã nhận/trả** và **khoản còn phải xử lý**. Khi bốn phần này truy được về cùng lần giao và bằng chứng, doanh nghiệp mới giải quyết được trả thiếu, trả thừa và thiếu tiền lẻ mà không làm sai số thu hộ hoặc che mất trách nhiệm bàn giao.

## Checklist nghiệm thu

- [ ] Mỗi lần giao tra được đúng vận đơn, đơn, kiện và phiên bản COD có hiệu lực; không suy tiền theo số kiện.
- [ ] Công thức và bảng kê tách số nhận, số trả, tiền ròng, phân bổ COD, khoản thiếu và khoản giữ thừa; thử được ca 500.000 đồng nhận, 10.000 đồng trả, COD 482.000 đồng.
- [ ] Thiếu tiền khi chưa có quyền ngoại lệ không thể bị ghi thành thu đủ hoặc tự giảm COD để hoàn tất giao.
- [ ] Hàng đã giao thực tế vẫn giữ POD và kết quả đúng dù phát hiện thu thiếu; ngoại lệ có người xử lý, không tự quy nợ cá nhân.
- [ ] Giao một phần đòi đúng phê duyệt, phạm vi kiện và COD; lưu trách nhiệm đối với kiện chưa giao.
- [ ] Giữ thừa để hoàn sau chỉ mở khi chính sách và xác nhận cho phép; hồ sơ có số dư, người phụ trách và hạn xử lý cụ thể.
- [ ] Nộp quỹ đổi người giữ tiền bằng biên bản nhưng không tự đóng khoản hoàn; lệch thực đếm mở chênh lệch bàn giao riêng, không tạo nghĩa vụ hoàn trùng.
- [ ] Hoàn chỉ giảm số dư khi kết quả được xác minh; chặn hoàn vượt phần còn phải hoàn, kể cả yêu cầu dùng mã mới.
- [ ] Thử gửi lại thu/hoàn cùng định danh nhiều lần: tổng tiền và số lần giao không tăng; thu bổ sung thật vẫn được ghi bằng căn cứ riêng.
- [ ] Thử POD đến trước tiền, cập nhật nghĩa vụ đến muộn và đồng bộ ngoại tuyến: giữ thời điểm, phiên bản, trạng thái chờ xác minh và dấu vết xung đột.
- [ ] Đối chiếu cùng ca, thời điểm và phương thức; tách quỹ tiền lẻ, chuyển khoản, COD, tiền giữ thừa và các dịch chuyển có chứng từ.
- [ ] Quyền đọc bằng chứng, phê duyệt điều chỉnh, hoàn và đóng ngoại lệ được xác định theo vai trò; nhật ký chung không lộ dữ liệu thanh toán không cần thiết.

## Tài liệu tham khảo

Các nguồn dưới đây dùng để đối chiếu mô hình sự kiện và điều kiện dịch vụ, không thay thế hợp đồng COD, thẩm quyền hoặc chính sách tiền mặt của doanh nghiệp trong bài. Ví dụ tiền, mã và phê duyệt là dữ liệu minh họa; không suy ra mọi nhà vận chuyển đều cho phép thu thiếu, giao một phần hay hoàn sau. Với tài liệu có nhiều phiên bản, tra bản hiện hành trên cổng chính thức trước khi đặc tả cho dịch vụ cụ thể.

1. [UPU — Convention Manual](https://www.upu.int/)
   Tra phần dịch vụ bưu kiện và cash-on-delivery để đối chiếu nghĩa vụ thu, chứng từ và xử lý tiền thu hộ trong phạm vi dịch vụ bưu chính tương ứng; không áp dụng mặc định cho mọi hợp đồng logistics nội địa.
2. [USPS — Domestic Mail Manual, mục Collect on Delivery](https://pe.usps.com/)
   Tra quy định chính thức của dịch vụ COD về số tiền cần thu, phương thức được chấp nhận và điều kiện giao; dùng làm ví dụ nhận diện ràng buộc theo từng dịch vụ, không coi là quy định áp dụng tại Việt Nam.
3. [GS1 — EPCIS và Core Business Vocabulary](https://www.gs1.org/standards/epcis)
   Tra mô hình sự kiện truy xuất về đối tượng, thời điểm, địa điểm và bối cảnh nghiệp vụ để thiết kế liên kết nhật ký quét kiện, lần giao và dấu vết sửa sai; chuẩn này không tự xác nhận việc nhận/trả tiền hay phê duyệt thay đổi COD.
