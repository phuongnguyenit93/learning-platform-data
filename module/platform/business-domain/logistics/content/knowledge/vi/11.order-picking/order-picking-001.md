# Giữ hàng cho đơn theo kho, số lượng và thời điểm cần xuất

> **Trọng tâm:** quyết định giữ hàng phải bảo vệ đúng nguồn, đúng lượng và đúng cửa sổ xử lý tại từng kho, không chỉ làm đẹp số tổng toàn mạng lưới. **Nguyên tắc cốt lõi:** chỉ một quyền thực hiện hợp lệ được tồn tại cho cùng phần nhu cầu; mọi thay nguồn, hủy hoặc hết hạn đều phải xét hàng vật lý, nhiệm vụ đang chạy và bằng chứng đã phát sinh.

## Mục tiêu học tập

- Phân biệt giữ hàng, nhiệm vụ lấy, kiện, vận đơn và lần giao để xác định đúng chứng cứ cho từng mốc hoàn tất.
- Tính lượng đủ điều kiện chưa giữ khi tồn cách ly và tồn đang giữ có phần giao nhau.
- Kiểm chứng phương án phân bổ theo kho đồng thời với quy cách kiện, năng lực và hạn bàn giao.
- Thiết kế quy tắc thay nguồn hoặc giải phóng mà không tạo hai quyền lấy cho cùng nhu cầu.
- Viết tiêu chí nghiệm thu cho quét trùng, sự kiện đến sai thứ tự, mất kết nối và chênh lệch COD mà không làm sai tồn kho.

Một đơn có đủ hàng trên báo cáo toàn mạng lưới vẫn có thể không xuất được đúng giờ: hàng nằm sai kho, một phần đang bị cách ly, phần khác đã hứa cho đơn trước, hoặc kho không còn ca lấy hàng phù hợp. Vì vậy, giữ hàng cho đơn không chỉ là trừ một con số khỏi tồn khả dụng. Đó là quyết định gắn **một nhu cầu cụ thể với một nguồn hàng đủ điều kiện**, tại kho xác định, với số lượng và cửa sổ thực hiện xác định.

Bài học tập trung vào nghiệp vụ logistics trước và trong bước lấy hàng. Các số liệu, mã đơn, hạn giờ, thẩm quyền và chính sách trong tình huống dưới đây là giả định học tập của một dịch vụ kho vận, không phải quy định chung cho mọi doanh nghiệp hay cấu hình bắt buộc của một phần mềm.

## 1. Giữ hàng bảo vệ điều gì?

Giữ hàng, còn gọi là đặt trước hoặc reservation, bảo vệ quyền sử dụng một phần nguồn cung cho một nhu cầu đã được chấp nhận. Sau khi giữ có hiệu lực, đơn khác không được tự lấy phần đó. Tuy nhiên, giữ hàng chưa chứng minh rằng nhân viên đã đi tới kệ, đã đóng kiện, đã bàn giao cho hãng vận chuyển hay khách đã nhận hàng.

Có thể hình dung ba lời xác nhận khác nhau:

- **Có nguồn:** kho có hàng phù hợp và phần này chưa dành cho nhu cầu khác.
- **Có thể thực hiện đúng hạn:** kho còn năng lực lấy, kiểm, đóng và bàn giao trong cửa sổ yêu cầu.
- **Đã thực hiện:** có chứng cứ ghi nhận số lượng thực tế đã qua từng điểm kiểm soát.

Giữ hàng thành công giải quyết trực tiếp lời xác nhận thứ nhất. Muốn dùng nó làm cơ sở cam kết xuất, phải kiểm tra thêm lời xác nhận thứ hai. Lời xác nhận thứ ba chỉ có sau hoạt động thực tế.

Tài liệu Oracle phân biệt liên kết nguồn cung với nhu cầu của reservation và chỉ thị di chuyển hàng của pick. Đây là cơ sở để không đồng nhất “đã giữ” với “đã lấy”. [Oracle: Overview of Reservations and Picks](https://docs.oracle.com/en/cloud/saas/supply-chain-and-manufacturing/25c/famml/overview-of-reservations-and-picks.html).

### 1.1. Các đối tượng phải tách riêng

| Đối tượng | Câu hỏi nghiệp vụ mà đối tượng trả lời | Không được suy diễn thành |
|---|---|---|
| Đơn hàng và dòng đơn | Khách cần mặt hàng nào, bao nhiêu, theo điều kiện nào? | Một đơn luôn bằng một kiện hoặc một vận đơn |
| Phân bổ giữ hàng | Phần nào của nhu cầu đang được bảo vệ ở nguồn nào? | Hàng đã rời kệ |
| Nhiệm vụ lấy hàng | Ai được lấy lượng nào, từ đâu, cho nhu cầu nào? | Quyền lấy mọi hàng cùng mã trong kho |
| Kiện hàng | Những đơn vị hàng thực tế nào đã được đóng chung và nhận diện bằng mã kiện? | Toàn bộ dòng đơn đã hoàn thành |
| Vận đơn | Phạm vi dịch vụ vận chuyển và các kiện liên quan là gì? | Chứng cứ khách đã nhận đủ |
| Lần giao | Một nỗ lực giao cụ thể đã xảy ra ở đâu và có kết quả gì? | Một kiện mới hay một lần xuất kho mới |
| Chứng từ thu hộ | Khoản nào đã thu, đã nộp, đã đối soát cho kiện hoặc vận đơn nào? | Tồn hàng còn khả dụng tại kho |

Một dòng đơn có thể giữ hàng tại hai kho. Mỗi kho phát sinh nhiệm vụ lấy riêng. Các nhiệm vụ tạo nhiều kiện, được liên kết với một hoặc nhiều vận đơn theo quy tắc dịch vụ. Một kiện có thể trải qua nhiều lần giao nhưng không vì thế được giữ và xuất lại nhiều lần.

### 1.2. Giữ hàng không phải chuyển quyền sở hữu

Kho dịch vụ có thể đang giữ cùng một SKU của nhiều chủ hàng. Mã hàng giống nhau không cho phép dùng hàng của chủ B để đáp ứng đơn của chủ A. Việc giữ hàng cũng không tự làm thay đổi chủ sở hữu, nghĩa vụ thanh toán hay thời điểm ghi nhận doanh thu. Những thay đổi đó cần căn cứ riêng ngoài phạm vi quyết định giữ hàng.

Ở tầng vận hành, hệ thống có thể giữ số lượng tại cấp kho trước, rồi mới xác định ô kệ hoặc thùng chứa khi phát hành nhiệm vụ lấy. Khi đó phải công khai mức chi tiết đã cam kết: “20 cuốn ở kho Nam” khác với “20 cuốn từ lô L7, tại ô N-03”. Không được hiển thị một vị trí lấy như đã chắc chắn nếu mới giữ ở cấp kho. Các hệ thống quản lý kho có thể tổ chức giữ hàng theo nhiều cấp chiều tồn kho, thay vì chỉ có một số tổng. [Microsoft: Reservations in Warehouse management](https://learn.microsoft.com/dynamics365/supply-chain/warehousing/reservations-in-warehouse-management).

## 2. Xác định đúng nguồn trước khi tính lượng được giữ

Một con số tồn chỉ có ý nghĩa khi biết nó đang đại diện cho tập hàng nào và tại thời điểm nào. Tối thiểu cần chốt:

1. Chủ hàng hoặc phạm vi được phép sử dụng hàng.
2. SKU, biến thể và đơn vị tính; quy đổi đóng gói nếu có.
3. Kho thực hiện; khu vực, vị trí, lô hoặc số sê-ri khi là điều kiện bắt buộc.
4. Tình trạng chất lượng và điều kiện xuất: đạt kiểm tra, không bị cách ly, không bị khóa theo quyết định nghiệp vụ.
5. Thời điểm chốt dữ liệu tồn và các biến động đã được ghi nhận.
6. Nguồn là hàng đang hiện hữu hay hàng dự kiến nhận trong tương lai.
7. Phần đã bị ràng buộc cho đơn khác, điều chuyển hoặc nhu cầu nội bộ khác.

Nếu đơn yêu cầu 3 thùng, mỗi thùng 12 cuốn, thì nhu cầu cơ sở là 36 cuốn. Tuy nhiên, 36 cuốn lẻ không mặc nhiên đáp ứng điều kiện “3 thùng nguyên”. Phải kiểm tra cả số lượng quy đổi và yêu cầu nguyên đơn vị đóng gói. Tương tự, tổng 36 cuốn chia thành hai lô không đáp ứng yêu cầu lấy duy nhất một lô nếu điều kiện dịch vụ không cho phép tách.

### 2.1. Phân biệt tồn vật lý, phần không dùng được và phần đã giữ

Trong một ảnh chụp tồn thống nhất về chủ hàng, SKU, đơn vị và kho, ký hiệu:

- `Q`: số lượng thực tế còn thuộc phạm vi tồn vật lý đang xét, bao gồm hàng tại kệ, đang lấy hoặc đang chờ bàn giao nhưng chưa được ghi nhận xuất khỏi phạm vi đó.
- `B`: phần không đủ điều kiện dùng cho nhu cầu mới, chẳng hạn hàng cách ly chất lượng.
- `R`: phần hàng vật lý đã được ràng buộc bởi các giữ hàng đang có hiệu lực.
- `A`: phần đủ điều kiện và chưa bị ràng buộc, có thể xem xét giữ mới.

Về mặt tập hàng, `A` là phần của `Q` nằm ngoài **hợp của B và R**. Khi B và R không trùng nhau, có thể tính `A = Q - B - R`. Nếu có hàng vừa bị giữ vừa bị cách ly, trừ cả hai lần sẽ sai:

```text
A = Q - số lượng thuộc ít nhất một trong hai nhóm B hoặc R
  = Q - (B + R - phần giao nhau của B và R)
```

Đây là cách diễn giải nghiệp vụ, không phải công thức áp dụng mù vào tên trường của mọi phần mềm. Có hệ thống đã loại hàng cách ly khỏi trường “tồn khả dụng”, hoặc đã trừ giữ hàng khi công bố số dư. Trừ lại một lần nữa sẽ tạo thiếu giả. Cũng không được tự bịa phần giao nhau nếu không có phân loại tồn hoặc bằng chứng đủ tin cậy.

Nếu kết quả đối chiếu âm, phải mở ngoại lệ để xác định quá giữ, sai đơn vị, sai phạm vi hoặc dữ liệu chưa đồng bộ. Đổi số âm thành 0 trên màn hình không giải quyết nghĩa vụ đã hứa cho các đơn.

### 2.2. Hàng dự kiến không phải hàng đang được phép lấy

Doanh nghiệp có thể cho phép liên kết nhu cầu với nguồn dự kiến, chẳng hạn một chuyến nhập đang trên đường. Cần tách rõ:

| Nguồn | Có thể dùng để lập kế hoạch? | Điều kiện để phát hành lấy hàng |
|---|---|---|
| Đã nhập, đạt chất lượng, còn khả dụng | Có | Kiểm tra lại phạm vi giữ, năng lực và thời hạn |
| Đã tới cổng nhưng chưa kiểm nhận | Có điều kiện | Chưa lấy như tồn đạt; cần hoàn tất kiểm nhận theo quy trình |
| Dự kiến nhận theo lịch | Có điều kiện, với mức chắc chắn riêng | Phải nhận đủ điều kiện trước thời điểm cần bắt đầu xử lý |
| Hàng hoàn đang chờ kiểm tra | Có thể theo dõi như nguồn tiềm năng | Không tái sử dụng trước quyết định nhận lại vào tồn đủ điều kiện |

Microsoft mô tả khả năng giữ trên hàng hiện hữu hoặc hàng đã đặt nhưng chưa nhận; điều này cho thấy “đã giữ” không tự nói rõ nguồn đã ở trong kho hay chưa. [Microsoft: Reserve inventory quantities](https://learn.microsoft.com/en-us/dynamics365/supply-chain/inventory/reserve-inventory-quantities).

Ví dụ, lịch xe nhập ghi 13:00 nhưng kho cần hoàn tất bàn giao đầu ra lúc 14:00. Nếu kiểm nhận, cất hoặc chuyển qua khu xử lý, lấy và đóng cần 90 phút thì không thể chỉ so sánh 13:00 < 14:00 để kết luận nguồn nhập kịp. Phải xét thời điểm nguồn trở thành **đủ điều kiện sử dụng**, không chỉ thời điểm xe được dự kiến đến.

## 3. Kho và hạn xuất là một cặp ràng buộc

“Cần xuất ngày D” chưa đủ để quyết định giữ. Với cùng một lượng hàng, kho có thể đáp ứng chuyến muộn nhưng không đáp ứng chuyến sớm. Nhu cầu phải làm rõ:

- Thời điểm mong muốn và thời điểm đã cam kết; hai mốc này có thể khác nhau.
- Sự kiện được dùng để đo “xuất”: hoàn tất đóng kiện, bàn giao được hãng chấp nhận, hay xe rời cổng.
- Hạn nhận hàng của chuyến hoặc của đối tác vận chuyển tại từng kho.
- Lịch ca, năng lực lấy, kiểm, đóng, in chứng từ và bàn giao còn lại.
- Địa chỉ đến, tuyến phục vụ và điều kiện cho phép tách kho, tách kiện, tách đợt.
- Múi giờ của các mốc nếu hoạt động qua nhiều vùng giờ.

Phải tính lùi từ mốc cam kết qua các công đoạn bắt buộc. Chẳng hạn, với quy ước cần hãng vận chuyển chấp nhận bàn giao trước 14:40, dự kiến bàn giao 10 phút, đóng và kiểm 20 phút, lấy 25 phút, dự phòng 5 phút, thì nhiệm vụ phải bắt đầu không muộn hơn 13:40. Đây là lịch mẫu khi các khoảng thời gian trên nối tiếp và chưa có ràng buộc bổ sung. Nếu kho xử lý song song, phải mô tả cách phân chia công việc và điểm chờ thực tế, không áp dụng phép cộng máy móc.

**Tồn khả dụng là giới hạn về hàng; năng lực còn lại là giới hạn về xử lý.** Nếu còn 50 cuốn nhưng chỉ còn khả năng xử lý 40 cuốn trước hạn, không được xác nhận 50 cuốn xuất đúng hạn chỉ nhờ đã giữ được đủ hàng. Các năng lực cũng phải được bảo vệ trước cạnh tranh giữa các đơn, thay vì tất cả đơn đều tham chiếu cùng một chỗ trống trong ca.

Ưu tiên đơn gấp có thể làm một đơn khác mất chỗ xử lý. Vì vậy, thay đổi ưu tiên cần xác định đơn bị ảnh hưởng, người có quyền quyết định và hạn mới được chấp thuận. Không được âm thầm đẩy nghĩa vụ trễ sang một dòng đơn ít được chú ý hơn.

## 4. Một quyết định giữ hàng cần để lại gì?

Bản ghi giữ hàng phải đủ để người vận hành trả lời: “Tôi đang bảo vệ lượng nào, cho ai, ở đâu, đến khi nào, và dựa vào quyết định nào?”. Không cần ép mọi doanh nghiệp dùng cùng tên trường, nhưng ý nghĩa nghiệp vụ phải rõ.

| Nhóm thông tin | Nội dung cần thể hiện | Lý do cần có |
|---|---|---|
| Nhu cầu | Đơn, dòng đơn, phiên bản nhu cầu, lượng còn cần thực hiện | Phân biệt yêu cầu hiện hành với yêu cầu đã sửa |
| Nguồn | Chủ hàng, SKU, đơn vị, kho, nguồn hiện hữu/dự kiến; lô nếu cần | Không dùng nhầm hàng hoặc nhầm mức chắc chắn |
| Lượng | Yêu cầu, giữ hiệu lực, đã lấy, đã xuất, thiếu chưa xử lý | Không cộng các trạng thái lồng nhau thành lượng mới |
| Thời gian | Hạn xuất, thời điểm bắt đầu cần thiết, thời hạn hiệu lực giữ | Nhận ra giữ hàng không còn phù hợp với lịch |
| Phạm vi thực hiện | Có được chia kho, chia đợt, lấy thiếu hoặc thay nguồn không | Ngăn tự mở rộng quyền xử lý |
| Kiểm soát thay đổi | Người hoặc quy tắc quyết định, lý do, phiên bản, tham chiếu thay thế | Truy lại vì sao giữ tăng, giảm hoặc chuyển kho |
| Bằng chứng thực tế | Nhiệm vụ lấy, lượt quét, kiện, bảng kê bàn giao liên quan | Đối chiếu lời hứa với hàng đã dịch chuyển |
| Ngoại lệ | Lượng bị ảnh hưởng, nguyên nhân, người xử lý, hạn xử lý | Không để “tạm dừng” thành nơi giữ hàng vô thời hạn |

### 4.1. Lượng đã lấy có thể là phần con của lượng đang giữ

Trong mô hình của bài học, giữ hiệu lực tiếp tục bảo vệ cả hàng đã lấy và đang chờ bàn giao. Nếu giữ 40 cuốn, đã lấy 15 cuốn và chưa xuất, thì tổng ràng buộc vẫn là 40, không phải 55. Trong 40 đó có 15 cuốn đã lấy và 25 cuốn chưa lấy.

Doanh nghiệp có thể dùng tên trạng thái khác hoặc chuyển từ ràng buộc reservation sang ràng buộc nhiệm vụ kho khi phát hành lấy. Dù cách biểu diễn nào, phải bảo đảm một lượng hàng chỉ bị trừ khỏi nguồn có thể hứa mới **một lần**, và không có khoảng trống để đơn khác lấy mất trong lúc đổi loại ràng buộc.

### 4.2. Giữ toàn bộ hay giữ một phần là chính sách, không phải kết quả tình cờ

Khi đơn cần 60 mà mới có 45 phù hợp, có ít nhất ba cách xử lý khác nhau:

- Giữ 45, công khai thiếu 15 và chờ quyết định xử lý phần thiếu.
- Không giữ phần nào vì dịch vụ chỉ chấp nhận giữ đủ toàn bộ.
- Giữ tạm 45 trong một thời hạn chờ nguồn, chưa cho phép phát hành lấy.

Không cách nào đúng cho mọi đơn. Phải chốt chính sách theo hợp đồng dịch vụ hoặc loại đơn, và ghi rõ hệ quả khi hết thời gian chờ. Nếu giữ một phần, “đã giữ” ở cấp đơn phải đi kèm tỷ lệ hoặc lượng cụ thể; một nhãn xanh không được che mất 15 còn thiếu.

## 5. Luồng giữ, thực hiện và thay đổi

Sơ đồ dưới đây mô tả quyết định nghiệp vụ, không ấn định công nghệ triển khai. Nhánh thiếu hàng và nhánh không kịp xử lý đều cần một quyết định có trách nhiệm trước khi tiếp tục.

```mermaid
flowchart TD
    A[Nhận nhu cầu theo phiên bản] --> B[Kiểm tra chủ hàng SKU đơn vị và hạn xuất]
    B --> C{Thông tin và quyền xử lý hợp lệ?}
    C -- Không --> D[Trả ngoại lệ để bổ sung hoặc sửa]
    C -- Có --> E[Đối chiếu nguồn theo từng kho]
    E --> F{Đủ nguồn đáp ứng điều kiện?}
    F -- Không --> G[Chọn giữ một phần chờ nguồn hoặc từ chối]
    G --> H[Ghi lượng thiếu người xử lý và hạn quyết định]
    F -- Có --> I[Kiểm tra năng lực và cửa sổ bàn giao]
    I --> J{Kịp hạn được chấp thuận?}
    J -- Không --> K[Đề nghị đổi kho đổi đợt hoặc đổi cam kết]
    K --> H
    J -- Có --> L[Xác nhận giữ theo kho và lượng]
    L --> M[Phát hành nhiệm vụ lấy đủ điều kiện]
    M --> N[Quét lấy kiểm và đóng theo thực tế]
    N --> O{Có thiếu hỏng hủy hoặc đổi yêu cầu?}
    O -- Có --> P[Tạm dừng phần ảnh hưởng và xử lý thay thế]
    P --> E
    O -- Không --> Q[Đối chiếu kiện với bảng kê bàn giao]
    Q --> R[Ghi xuất đúng lượng được chấp nhận]
    R --> S[Tiêu dùng ràng buộc tương ứng một lần]
    S --> T[Theo dõi phần còn mở nếu có]
```

### 5.1. Vòng đời của phần giữ

Có thể dùng các ý nghĩa sau, dù tên trạng thái hiển thị khác nhau:

| Trạng thái hoặc mốc | Ý nghĩa | Điều không được làm |
|---|---|---|
| Đề xuất | Đã tính phương án nhưng chưa bảo vệ nguồn | Phát hành lấy dựa vào đề xuất như đã xác nhận |
| Có hiệu lực | Nguồn đã được bảo vệ theo phạm vi và phiên bản | Cho đơn khác chiếm cùng phần hàng |
| Tạm dừng phần ảnh hưởng | Có vấn đề nguồn, lịch hoặc yêu cầu cần giải quyết | Tự xem phần đó là tự do hoặc vẫn cho lấy tiếp |
| Đang thực hiện | Nhiệm vụ lấy/đóng đang sử dụng phần giữ | Hết hạn tự động rồi cấp lại cùng hàng cho người khác |
| Đã tiêu dùng một phần/toàn bộ | Lượng tương ứng đã được xuất theo căn cứ được chấp nhận | Ghi xuất lại khi nhận bản tin lặp |
| Đã giải phóng | Ràng buộc không còn hiệu lực theo quyết định hợp lệ | Suy rằng hàng vật lý chắc chắn đã quay lại kệ |

Tạm dừng là biện pháp ngăn quyết định sai lan tiếp, không phải cách xóa vấn đề. Cần chỉ rõ dừng 5 cuốn hay toàn bộ 60 cuốn, có cho xử lý phần không ảnh hưởng hay không, ai phải quyết định và trước thời điểm nào.

### 5.2. Hủy và hết hạn phải xét hàng đã ở đâu

- **Chưa phát hành lấy:** có thể giải phóng theo chính sách nếu không còn nghĩa vụ giữ.
- **Đã phát hành nhưng chưa xác nhận lấy:** phải xác nhận nhiệm vụ đã được dừng, kể cả trên thiết bị đang mất mạng, trước khi cấp phần đó cho nhiệm vụ khác.
- **Đã lấy hoặc đóng:** cần dừng, kiểm đếm và xác định hàng quay lại tồn đạt, bị cách ly hay tiếp tục giữ. Hủy nhu cầu không tự đưa kiện vật lý về ô kệ.
- **Đã bàn giao xuất kho:** không còn là giải phóng giữ trước xuất. Nếu hàng quay lại, phải đi qua luồng hoàn và kiểm nhận; không tăng tồn khả dụng chỉ bằng thao tác hủy đơn.

Thời hạn giữ giúp chống chiếm hàng kéo dài, nhưng hết hạn không được vượt qua chứng cứ hàng đã dịch chuyển. Nếu chưa biết nhân viên có lấy khi ngoại tuyến hay chưa, giữ trạng thái cần đối chiếu và chặn cấp trùng là lựa chọn an toàn hơn việc coi như “chưa làm gì”.

### 5.3. Thay nguồn phải thay cả nghĩa vụ và quyền lấy

Khi chuyển 5 cuốn từ kho Nam sang kho Bắc, phải kiểm tra đồng thời: Bắc có hàng đủ điều kiện, có năng lực kịp hạn, Nam không tiếp tục lấy 5 cuốn cũ, và tổng lượng đáp ứng dòng đơn không bị tăng ngoài yêu cầu.

Một quyết định thay thế hợp lệ phải có hai kết quả có thể quan sát:

1. Thành công trọn vẹn: nguồn mới có hiệu lực, phần cũ không còn quyền lấy, nhiệm vụ và lịch liên quan theo cùng phiên bản mới.
2. Chưa thành công: giữ nguyên trạng thái được kiểm soát hoặc tạm dừng; không phát hành hai quyền lấy song song cho cùng phần nhu cầu.

Có thể cần bảo vệ tạm nguồn mới trong lúc đổi, nhưng phần bảo vệ chuẩn bị đó không phải 5 cuốn bổ sung được phép xuất cho đơn. Nếu đổi thất bại, phải giải quyết cả phần bảo vệ tạm theo thời hạn và trách nhiệm đã quy định, tránh treo hàng ở hai kho.

## 6. Ví dụ hoàn chỉnh: đủ hàng toàn mạng lưới nhưng phải đổi phương án giữ

### 6.1. Dữ kiện và chính sách của tình huống

Ngày D, lúc 09:00, chủ hàng A có đơn `DH-1101`, dòng `L1`, cần **60 cuốn vở SKU S-V**. Hạn của đơn là được hãng vận chuyển chấp nhận bàn giao toàn bộ hàng không muộn hơn **15:00 ngày D**. Tất cả giờ trong tình huống dùng cùng múi giờ.

Quy tắc đã được chấp thuận:

- Cho phép chia dòng đơn giữa kho Bắc và kho Nam, không thay chủ hàng hoặc SKU.
- Mỗi kiện đóng 15 cuốn. Kế hoạch xuất hoàn chỉnh phải tạo đủ 4 kiện; không đóng một kiện 10 cuốn thay cho 15 cuốn.
- Phân bổ giữ ban đầu có thể ở mức số cuốn; trước khi phát hành đóng kiện phải có phương án đủ bội số 15 tại từng kho.
- Không lấy hàng cách ly; hàng dự kiến nhập chưa được coi là nguồn để phát hành lấy.
- Trong tình huống này, tồn vật lý chỉ giảm khi ghi nhận bàn giao xuất được hãng vận chuyển chấp nhận. Lấy hoặc chuyển sang khu chờ không giảm tổng tồn vật lý của kho.
- Hạn chấp nhận bàn giao của chuyến tại Bắc là 14:40; tại Nam là 14:00. Cả hai đều sớm hơn hạn đơn 15:00.
- Lượng ở các bảng đều tính bằng cuốn, cùng chủ A, cùng SKU S-V. Giả định có truy vết đủ để xác định hàng bị cách ly có thuộc phần đang giữ hay không.

Tồn và năng lực tại 09:00:

| Chỉ tiêu | Kho Bắc | Kho Nam | Tổng |
|---|---:|---:|---:|
| Tồn vật lý Q | 90 | 40 | 130 |
| Cách ly B | 10 | 5 | 15 |
| Đã giữ cho các đơn cũ R cũ | 30 | 10 | 40 |
| Phần giao nhau giữa B và R cũ | 0 | 0 | 0 |
| Hàng đạt và chưa giữ A | 50 | 25 | 75 |
| Năng lực còn có thể dành cho đơn này trước hạn chuyến | 40 | 20 | 60 |

Có 75 cuốn khả dụng vật lý nhưng tại thời điểm này chỉ có năng lực xử lý tổng cộng 60 cuốn cho đơn. Phương án **Bắc 40, Nam 20** giữ đủ 60 cuốn và không vượt năng lực hiện có, nhưng **chưa đủ điều kiện phát hành đóng kiện** vì mỗi kho chưa có lượng là bội số 15. Phải xử lý điểm không phù hợp này trước khi phát hành nhiệm vụ lấy theo kế hoạch kiện.

Đây là khác biệt quan trọng giữa khả năng giữ nguồn và khả năng thực hiện phương án cuối cùng. Bộ phận điều phối không được báo “kế hoạch xuất hoàn chỉnh đã sẵn sàng” chỉ vì tổng 40 + 20 bằng 60. Nếu dịch vụ yêu cầu phương án đóng kiện hợp lệ ngay khi xác nhận giữ, phải để phương án này ở mức đề xuất hoặc giữ có điều kiện thay vì xác nhận sẵn sàng lấy. Trong tình huống này, chính sách cho phép giữ nguồn trước, nhưng chặn phát hành lấy cho tới khi hoàn chỉnh phương án kiện và lịch.

Sau khi giữ nguồn ban đầu, lượng chưa bị ràng buộc là Bắc `90 - 10 - 30 - 40 = 10`, Nam `40 - 5 - 10 - 20 = 5`, tổng 15 cuốn. Tồn vật lý vẫn là 130 cuốn, chưa có cuốn nào xuất.

### 6.2. Năm cuốn đã giữ tại Nam bị cách ly

Lúc 10:00, kiểm tra phát hiện 5 cuốn trong phần 20 cuốn của `DH-1101` tại Nam không đạt chất lượng. Kho cách ly 5 cuốn này. Phần cách ly Nam tăng từ 5 lên 10; trong đó 5 cuốn giao với phần giữ đang có hiệu lực.

Trong lúc chờ quyết định thay thế:

```text
Kho Nam:
Q = 40
B = 10
R = 10 của đơn cũ + 20 của DH-1101 = 30
Phần giao B và R = 5
A = 40 - (10 + 30 - 5) = 5 cuốn
```

Nếu tính `40 - 10 - 30 = 0` thì đã trừ hai lần 5 cuốn vừa giữ vừa cách ly. Nếu xóa ngay 5 cuốn giữ bị cách ly rồi coi đơn đã được xử lý đủ, lại làm mất dấu nghĩa vụ còn thiếu của đơn. Cách xử lý đúng là xác định 5 cuốn bị ảnh hưởng, dừng quyền lấy phần đó, giữ lịch sử phát hiện và giải quyết nguồn thay thế.

Đồng thời, 15 cuốn còn đạt tại Nam tạo được một kiện hợp lệ. Kho Bắc cần tăng từ 40 lên 45 để tạo ba kiện. Như vậy, hướng đổi nguồn 5 cuốn vừa bù thiếu chất lượng vừa giải quyết phương án đóng kiện, nhưng chỉ khả thi nếu Bắc có thêm năng lực.

### 6.3. Thay thế được phê duyệt và hoàn tất lúc 10:10

Điều phối xác nhận Bắc còn 10 cuốn hàng đạt chưa giữ, nhưng năng lực trước đó chỉ là 40. Trưởng ca phê duyệt bố trí thêm năng lực xử lý 5 cuốn cho đơn trước hạn 14:40, không lấy mất chỗ đã cam kết cho đơn khác. Sau khi đối chiếu quyền thực hiện tại Nam, quyết định thay thế chuyển **5 cuốn nhu cầu** từ Nam sang Bắc.

Kết quả được ghi nhận như một thay đổi có cùng mã tham chiếu và phiên bản mới:

- Giữ của đơn tại Bắc: từ 40 lên **45**.
- Giữ của đơn tại Nam: từ 20 xuống **15**; phần 5 bị cách ly không còn giữ cho đơn nhưng vẫn cách ly.
- Tổng giữ có hiệu lực của đơn: **60**, không phải 65.
- Kế hoạch kiện: Bắc 3 kiện × 15; Nam 1 kiện × 15.
- Năng lực được xác nhận cho đơn: Bắc 45, Nam ít nhất 15, trước các hạn chuyến tương ứng.
- Kế hoạch và nhiệm vụ cũ không được dùng để phát hành lấy 20 tại Nam.

Nếu bảo vệ tạm 5 cuốn tại Bắc để chuẩn bị thay thế, chỉ được chuyển thành phân bổ chính thức khi phần 5 cũ tại Nam được xử lý cùng quyết định. Không có thời điểm hợp lệ để hai kho cùng được phép lấy tổng 65 cuốn cho nhu cầu 60 cuốn.

Ảnh chụp sau thay thế:

| Chỉ tiêu | Kho Bắc | Kho Nam | Tổng |
|---|---:|---:|---:|
| Tồn vật lý | 90 | 40 | 130 |
| Cách ly | 10 | 10 | 20 |
| Giữ cho đơn cũ | 30 | 10 | 40 |
| Giữ cho DH-1101 | 45 | 15 | 60 |
| Giao nhau giữa cách ly và giữ hiệu lực | 0 | 0 | 0 |
| Hàng đạt chưa giữ | 5 | 5 | 10 |

Tổng hàng khả dụng cho nhu cầu mới giảm từ 15 xuống 10 cuốn vì có thêm 5 cuốn bị cách ly, không phải vì đơn mới tăng nhu cầu. Kiểm tra bảo toàn tại đây: `130 = 20 cách ly + 40 giữ cũ + 60 giữ đơn này + 10 chưa giữ`.

Kho Nam có thông tin dự kiến nhập thêm 12 cuốn lúc 13:00 nhưng chưa xác nhận nhận đạt trước thời điểm cần xử lý. Nguồn này được theo dõi riêng và **không cộng vào các bảng tồn vật lý của tình huống**. Không dùng 12 cuốn dự kiến để che 5 cuốn thiếu trước khi việc nhận hàng và lịch xử lý thực sự đủ điều kiện.

### 6.4. Lấy, đóng và bàn giao theo từng kho

Kế hoạch hợp lệ tạo các kiện:

| Kho | Kiện | Lượng mỗi kiện | Liên kết vận chuyển giả định |
|---|---|---:|---|
| Bắc | KA1, KA2, KA3 | 15 cuốn | Cùng thuộc VD-BAC, vẫn theo dõi riêng từng kiện |
| Nam | KB1 | 15 cuốn | Thuộc VD-NAM |

Nhân viên chỉ lấy theo phân bổ đã thay đổi. Mỗi lượt xác nhận thực tế phải đối chiếu đúng nhiệm vụ, SKU, nguồn và lượng. Nếu Nam nhận lại bản tin cũ “giữ 20”, bản tin đó không được khôi phục quyền lấy 5 cuốn đã bị thay thế. Nếu Bắc gửi lại cùng một xác nhận lấy, không tăng lượng đã lấy từ 45 lên 90.

Cả ba kiện Bắc được chấp nhận bàn giao trước 14:40; kiện Nam trước 14:00. Bằng chứng bàn giao phải xác định đúng danh sách kiện được hãng nhận, thời điểm nhận và bên giao nhận. Nếu bảng kê dự kiến có đủ bốn kiện nhưng thực tế hãng chỉ nhận ba, không được ghi xuất cả bốn dựa vào bảng kê dự kiến.

Ở đây, giả định hãng đã chấp nhận đủ bốn kiện, tổng 60 cuốn. Mỗi lượng xuất tiêu dùng đúng phần giữ tương ứng một lần. Sau bàn giao:

| Chỉ tiêu | Kho Bắc | Kho Nam | Tổng |
|---|---:|---:|---:|
| Tồn vật lý còn lại | 45 | 25 | 70 |
| Cách ly | 10 | 10 | 20 |
| Giữ cho đơn cũ | 30 | 10 | 40 |
| Giữ còn mở của DH-1101 tại kho | 0 | 0 | 0 |
| Hàng đạt chưa giữ | 5 | 5 | 10 |
| Đã xuất cho DH-1101 | 45 | 15 | 60 |

Kiểm tra vật lý: `130 ban đầu = 70 còn trong kho + 60 đã xuất`. Các giữ hàng cũ không đổi. Việc xuất 60 cuốn không làm xuất được 5 cuốn cách ly, cũng không tự giải phóng 40 cuốn của đơn cũ.

Kho đã hoàn thành phần xuất của đơn, nhưng khách chưa nhất thiết nhận đủ. Trạng thái “đã xuất đủ” không được dùng thay “đã giao đủ”.

### 6.5. Giao một phần và lệch COD không được làm sống lại giữ hàng

Giả định chính sách thu hộ đã được phê duyệt là 10.000 đồng/cuốn, không có khoản phí hoặc điều chỉnh khác. Mỗi kiện 15 cuốn có COD dự kiến 150.000 đồng; toàn đơn 600.000 đồng.

KA1, KA2 và KB1 có bằng chứng giao hàng hợp lệ, mỗi kiện thu 150.000 đồng. KA3 có một lần giao không thành công, vẫn đang do đơn vị vận chuyển giữ, chưa có bằng chứng giao thành công và chưa thu tiền.

Kết quả phải tách riêng:

- Đã xuất kho: 60 cuốn.
- Đã giao thành công: 45 cuốn trong ba kiện.
- Chưa giao xong: 15 cuốn trong KA3; không phải 15 cuốn còn khả dụng ở kho Bắc.
- Đã thu hợp lệ: 450.000 đồng.
- COD dự kiến chưa thu của KA3: 150.000 đồng, chưa phải tiền đã thu nhưng bị thiếu khi nộp.

Bảng kê thô vô tình lặp lại phiếu thu `PT1` của KA1 một lần, làm tổng hiển thị 600.000 đồng. Đối chiếu theo phiếu thu và kiện cho thấy chỉ có ba khoản thu độc lập, tổng đúng là 450.000 đồng. Không được chỉ thấy con số trùng tổng dự kiến rồi kết luận đã giao và thu đủ.

Nếu quỹ xác nhận chỉ nhận 440.000 đồng, chênh lệch cần xử lý là `450.000 - 440.000 = 10.000 đồng` ở bước nộp tiền. Không gộp 150.000 đồng chưa thu của KA3 vào khoản thiếu quỹ này. Cũng không được tăng tồn kho, giảm lượng xuất hay khôi phục reservation để làm số tiền “khớp”. Trách nhiệm giải trình nằm ở lượt giao, phiếu thu, bảng kê nộp tiền và người đang giữ tiền, không phải ở việc cấp lại hàng cho đơn đã xuất.

### 6.6. Sản phẩm phân tích giao cho vận hành

Hồ sơ của `DH-1101/L1` phải nối được quyết định giữ với kết quả thực tế, thay vì chỉ ghi nhãn “hoàn tất”. Bảng sau là bản chốt của tình huống, đọc cùng các ảnh chụp tồn ở trên:

| Điểm kiểm soát | Quyết định hoặc kết quả đã chốt | Căn cứ và phần còn mở |
|---|---|---|
| 09:00 | Bảo vệ nguồn Bắc 40, Nam 20; chưa phát hành lấy | Chưa có phương án kiện nguyên tại từng kho; không gọi là sẵn sàng xuất |
| 10:00 | Dừng quyền lấy 5 cuốn Nam bị cách ly | Phân loại cho thấy 5 cuốn thuộc giao của cách ly và giữ; không trừ hai lần |
| 10:10 | Thay nguồn thành Bắc 45, Nam 15; tổng vẫn 60 | Có thêm năng lực Bắc được duyệt và đã xử lý quyền cũ Nam; phương án 3 kiện Bắc, 1 kiện Nam |
| Bàn giao | Xuất Bắc 45, Nam 15; giữ còn mở của đơn bằng 0 | Bằng chứng hãng nhận KA1, KA2, KA3, KB1 đúng hạn từng kho; tổng tồn còn 70 |
| Sau giao | Giao thành công 45; KA3 còn 15 đang trong luồng giao nhận | POD theo kiện, không suy từ trạng thái đã xuất |
| Đối soát | Thu hợp lệ 450.000; chưa thu 150.000; thiếu nộp 10.000 đồng | Loại bản gửi lặp PT1; tiền thực nhận quỹ 440.000; không điều chỉnh số hàng |

Ba lựa chọn thiết kế quan trọng:

1. **Tách “đã bảo vệ nguồn” khỏi “được phép lấy”.** Điều này cho phép giữ 40/20 theo chính sách mà không phát hành kế hoạch kiện bất khả thi. Khi kiểm thử, đủ tổng 60 chưa phải điều kiện đủ để mở nhiệm vụ.
2. **Thay nguồn theo một quyết định và phiên bản có liên kết.** Bắc tăng 5 phải đi cùng việc Nam mất quyền lấy 5 cũ; nếu chưa xác nhận được quyền cũ thì chưa phát hành phần thay thế. Như vậy một bản tin cũ không thể biến nhu cầu 60 thành quyền lấy 65.
3. **Tách sổ hàng, kết quả giao và sổ tiền.** KA3 giao thất bại không hủy sự kiện xuất đã có căn cứ; PT1 lặp không tạo khoản thu mới. Mỗi chênh lệch được giao cho đúng người giữ hàng hoặc tiền, không chữa chéo bằng sửa tồn.

Các tiêu chí đầu-cuối để nghiệm thu hồ sơ mẫu:

| Given — dữ kiện | When — tác động | Then — kết quả quan sát được |
|---|---|---|
| Phân bổ 40/20 và kiện bắt buộc 15 | Yêu cầu phát hành lấy đủ đơn | Bị chặn với lý do kế hoạch kiện chưa hợp lệ; nguồn được bảo vệ không bị hiểu là đã lấy |
| 5 cuốn Nam bị cách ly, Bắc có nguồn và thêm năng lực được duyệt | Thay nguồn hoàn tất | Chỉ bản cuối cho lấy 45/15; 5 cách ly vẫn bị chặn; tổng quyền lấy 60 |
| Bảng kê dự kiến có bốn kiện | Hãng chỉ chấp nhận ba kiện bất kỳ | Chỉ ghi xuất lượng của ba kiện được nhận; kiện thứ tư còn ràng buộc và có vị trí, người chịu trách nhiệm; không đánh dấu xuất đủ |
| Đã nhận đủ bốn kiện như kết quả chính | Nhận lại cùng xác nhận bàn giao | Tồn còn 70, lượng xuất 60 và giữ mở 0 không đổi; lưu quan hệ bản gửi lặp |
| KA3 chưa giao; PT1 bị lặp; quỹ nhận 440.000 | Chốt đối soát | Kết quả đúng là 45 cuốn đã giao, 450.000 đã thu, 150.000 chưa thu, 10.000 thiếu nộp; không mở lại giữ hàng |

Nhánh “hãng chỉ nhận ba kiện” là phép thử ngoại lệ độc lập, không cộng thêm vào kết quả chính đã nhận đủ bốn kiện. Nếu một kiện chưa được chấp nhận bàn giao, chưa tiêu dùng ràng buộc của kiện đó; phải xét tiếp hạn chuyến và quyết định giữ, đổi chuyến hoặc thu hồi vật lý.

## 7. Nhật ký quét mã: bằng chứng phải đủ ngữ cảnh

Một lượt quét chỉ có ý nghĩa khi biết nó xác nhận hoạt động nào. Quét mã kiện tại cửa kho có thể xác nhận kiểm tra trước bàn giao, không đương nhiên là hãng đã chấp nhận trách nhiệm. Quét mã SKU tại kệ không chứng minh khách nhận hàng.

Để đối chiếu một sự kiện tác động tới giữ hàng, tối thiểu cần biết:

- Mã sự kiện hoặc tham chiếu giao dịch để nhận diện bản ghi gửi lại.
- Nhu cầu, phiên bản giữ và nhiệm vụ kho liên quan.
- Mã hàng hoặc kiện, số lượng và đơn vị; nguồn/đích khi có dịch chuyển.
- Công đoạn, kho hoặc điểm quét; người thực hiện và thiết bị khi phục vụ điều tra.
- Thời điểm hoạt động xảy ra và thời điểm hệ thống tiếp nhận.
- Kết quả đối chiếu: chấp nhận, lặp, mâu thuẫn, chờ bổ sung hoặc bị từ chối, kèm lý do.

GS1 EPCIS phân biệt thời gian sự kiện với thời gian bản ghi được tiếp nhận trong kho dữ liệu. Sự phân biệt này hữu ích khi thiết bị gửi chậm, nhưng bản thân dấu thời gian không thay cho kiểm tra quan hệ trước sau và chứng cứ nghiệp vụ. [GS1: EPCIS Standard](https://ref.gs1.org/standards/epcis/).

### 7.1. Quét trùng

Cần phân biệt hai tình huống:

- Một xác nhận lấy 15 cuốn được gửi lại do chưa nhận phản hồi: tác động số lượng chỉ một lần.
- Nhân viên thực sự lấy hai phần, mỗi phần 15 cuốn: đó có thể là hai nghiệp vụ khác nhau và phải có nhận diện, lượng lũy kế cùng phạm vi quyền lấy tương ứng.

Chặn mọi lượt quét cùng mã SKU sẽ làm mất nghiệp vụ thật. Chấp nhận mọi bản tin có giờ khác nhau sẽ tạo lượng giả. Tiêu chí nhận diện lặp phải dựa trên nghiệp vụ và định danh thích hợp, không chỉ dựa vào nội dung gần giống.

### 7.2. Cập nhật sai thứ tự

Ví dụ, sự kiện “đóng KA1” xảy ra lúc 13:30 nhưng tới hệ thống lúc 14:50, sau khi đã nhận chứng cứ bàn giao KA1 lúc 14:35. Hệ thống phải bổ sung lịch sử hợp lệ mà không đưa kiện từ “đã bàn giao” lùi về “đang đóng”, không cộng lại hàng vào kho và không khôi phục phần giữ đã tiêu dùng.

Ngược lại, một sự kiện tuy có thời điểm khai báo sớm nhưng mâu thuẫn với vị trí hoặc số lượng không được tự động chấp nhận chỉ nhờ sắp theo giờ. Cần kiểm tra ngữ cảnh và chuyển người có trách nhiệm xác minh khi chưa đủ căn cứ. Chênh đồng hồ thiết bị là một lý do phải giữ cả thời điểm tiếp nhận và tham chiếu quy trình.

### 7.3. Mất kết nối

Nếu nhân viên đã nhận nhiệm vụ lấy 15 cuốn rồi mất mạng, điều phối không được giao lại cùng 15 cuốn cho người khác chỉ vì chưa thấy xác nhận trên máy chủ. Cần xác định quyền thực hiện còn hiệu lực, trạng thái trên thiết bị và hàng vật lý.

Quy tắc dịch vụ phải nêu rõ công việc nào được tiếp tục ngoại tuyến, giới hạn lượng và khoảng thời gian, cách dừng nhiệm vụ, và cách xử lý khi yêu cầu hủy đến trong lúc nhân viên chưa nhận được. Khi kết nối trở lại, đối chiếu lượng thực tế và phiên bản nhiệm vụ trước khi mở lại nguồn cho nhu cầu khác. Nếu có hai xác nhận mâu thuẫn, giữ bằng chứng của cả hai và khoanh phần tranh chấp; không xóa một bản ghi để làm màn hình gọn hơn.

## 8. Quy tắc nghiệp vụ và tiêu chí nghiệm thu minh họa

Các tiêu chí sau áp dụng cho chính sách giả định của tình huống. Khi đưa vào dịch vụ thật, cần thay các ngưỡng, thời hạn và quyền phê duyệt bằng quyết định đã được đơn vị vận hành chấp nhận.

| Mã | Điều kiện hoặc sự kiện | Kết quả cần quan sát để nghiệm thu |
|---|---|---|
| GH-01 | Đơn của chủ A yêu cầu S-V, nguồn tìm thấy của chủ B | Không xác nhận giữ từ nguồn B chỉ vì trùng SKU; chỉ ra lý do không đủ điều kiện |
| GH-02 | Hai nhu cầu cạnh tranh phần hàng cuối cùng | Tổng quyền sử dụng được xác nhận không vượt nguồn đủ điều kiện; bên không được giữ nhận lượng thiếu rõ ràng |
| GH-03 | Có đủ hàng nhưng kho không kịp hạn bàn giao | Không xác nhận sẵn sàng xuất đúng hạn; thể hiện ràng buộc năng lực hoặc lịch đang thiếu |
| GH-04 | Giữ một phần theo chính sách được phép | Hiển thị đồng thời lượng giữ, lượng chưa đáp ứng, người xử lý và hạn quyết định; không báo đủ toàn đơn |
| GH-05 | Một phần đang giữ bị cách ly | Chặn lấy đúng phần ảnh hưởng; không trừ trùng phần giao và không xóa lịch sử nghĩa vụ |
| GH-06 | Chuyển 5 cuốn từ Nam sang Bắc | Chỉ phiên bản cuối có quyền lấy Bắc 45, Nam 15; tổng 60; bản tin cũ không khôi phục Nam 20 |
| GH-07 | Hết hạn giữ trong khi đã có nhiệm vụ ngoại tuyến | Không tự cấp lại phần có thể đã lấy; có bước xác minh và người chịu trách nhiệm xử lý |
| GH-08 | Gửi lại cùng xác nhận lấy hoặc xuất | Không tăng lượng lũy kế hoặc giảm tồn lần thứ hai; vẫn truy ra bản ghi gốc và lần gửi lại |
| GH-09 | Bản ghi đóng kiện đến sau bàn giao hợp lệ | Bổ sung lịch sử mà không làm lùi trạng thái hoặc mở lại giữ đã tiêu dùng |
| GH-10 | Bảng kê dự kiến bốn kiện, hãng chỉ nhận ba | Chỉ ghi xuất lượng thuộc ba kiện được chấp nhận; kiện chưa nhận có vị trí và trách nhiệm rõ ràng |
| GH-11 | Hủy sau khi hàng đã đóng nhưng chưa bàn giao | Không tự coi hàng là sẵn sàng cấp mới; chỉ mở lại nguồn sau đối chiếu, kiểm đếm và quyết định tồn |
| GH-12 | KA3 giao thất bại, ba kiện khác có POD hợp lệ | Đơn đã xuất đủ nhưng mới giao 45 cuốn; không xuất lại hoặc giữ mới 15 cuốn chỉ từ kết quả giao thất bại |
| GH-13 | Bảng kê thu hộ lặp PT1 và tiền nộp là 440.000 đồng | Thu hợp lệ 450.000, lệch nộp 10.000, chưa thu 150.000 được tách riêng; không điều chỉnh hàng để cân tiền |

Không nên chỉ nghiệm thu bằng một ảnh chụp trạng thái cuối. Với trường hợp quét trùng hoặc thay nguồn, cần xem cả lịch sử, lượng tác động và quyền thực hiện còn lại. Kết quả “đủ 60” vẫn sai nếu đã tạo hai nhiệm vụ có thể cùng lấy thêm 5 cuốn.

## 9. Xử lý các thay đổi nhu cầu thường gặp

### Tăng lượng sau khi đã giữ

Giữ 60 không có nghĩa tăng yêu cầu lên 75 sẽ tự giữ thêm 15. Phần tăng phải được kiểm tra lại nguồn, khả năng đóng kiện và lịch xử lý. Phần cũ vẫn có lịch sử và trạng thái riêng. Nếu không thể đáp ứng phần tăng, phải thể hiện 60 đã được bảo vệ và 15 đang chờ, hoặc áp dụng đúng chính sách toàn bộ của đơn; không âm thầm làm mất phần cũ.

### Giảm lượng khi một phần đã lấy

Nếu giảm 60 còn 45 khi đã lấy 30, có thể cân nhắc giải phóng 15 chưa lấy trong phần còn lại. Tuy nhiên, kho phải xác định chính xác nhiệm vụ nào bị giảm, đơn vị đóng gói có còn hợp lệ và thiết bị nào cần nhận thay đổi. Nếu 60 đã đóng bốn kiện, phải có quyết định dỡ hoặc loại kiện khỏi kế hoạch, kiểm đếm và xử lý nhãn/chứng từ cũ. Không để một kiện đã hủy vẫn xuất theo nhãn còn hiệu lực.

### Đổi hạn xuất

Dời muộn không chỉ là sửa giờ trên đơn: nguồn dự kiến, lô, điều kiện chất lượng và chỗ trong ca có thể phải xét lại. Dời sớm càng không biến giữ hiện có thành năng lực xử lý sớm hơn. Cần lưu cả hạn đã cam kết trước đó và hạn thay đổi được chấp thuận, tránh xóa dấu vết trễ bằng cách ghi đè lịch.

### Đổi kho sau khi đã lấy

Hàng tại Bắc không trở thành tồn tại Nam bằng cách sửa tên kho trên phân bổ. Nếu cần chuyển vật lý, phải có luồng điều chuyển và thời gian tương ứng, hoặc trả phần đã lấy về nguồn hợp lệ rồi tạo phương án khác. Quyết định giữ theo kho không thay thế bằng chứng bàn giao giữa các địa điểm.

### Thiếu thực tế so với lượng đã giữ

Nhân viên được giao lấy 15 nhưng chỉ tìm thấy 12. Không xác nhận đủ 15 để giữ tiến độ trên màn hình. Ghi thực lấy 12, phần thiếu 3, vị trí, thời điểm và người kiểm tra. Nếu chính sách yêu cầu kiện nguyên 15, chưa được đóng một kiện hợp lệ từ 12. Điều phối quyết định kiểm kê, bổ sung nguồn, đổi kế hoạch hay báo thiếu; không tự lấy từ phần của đơn khác.

## Lỗi thường gặp và cách sửa

| Cách làm sai | Hệ quả trong vận hành | Cách sửa cụ thể |
|---|---|---|
| Cộng tồn các kho rồi giữ như một kho chung | Đủ toàn mạng lưới nhưng không có kho phục vụ tuyến đến và kịp chuyến | Chốt lượng theo kho thực hiện; đối chiếu tuyến, hạn chuyến và năng lực từng kho trước cam kết |
| Đồng nhất giữ với sẵn sàng lấy | Phương án 40/20 bảo vệ đủ nguồn nhưng không đóng được kiện nguyên tại từng kho | Dùng chốt riêng trước phát hành lấy: quy cách kiện, năng lực và lịch đều phải hợp lệ |
| Trừ cách ly, giữ và đã lấy như ba nhóm luôn độc lập | Tạo thiếu giả vì trừ hai lần phần giao hoặc phần con | Xác định phạm vi tập hàng và thời điểm chuyển ràng buộc; ví dụ đã lấy 15 trong giữ 40 thì tổng ràng buộc vẫn là 40 |
| Giải phóng tự động vì chưa thấy phản hồi | Thiết bị mất mạng có thể đã lấy hàng, sau đó hàng bị cấp lần nữa | Khoanh phần chưa rõ; xác minh nhiệm vụ và vị trí vật lý trước khi mở nguồn, không dùng sự im lặng làm bằng chứng chưa lấy |
| Chỉ đổi lượng trên báo cáo, không thu hồi quyền lấy cũ | Thiết bị còn nhiệm vụ Nam 20 dù bản mới chỉ cho Nam 15, gây lấy thừa | Liên kết thay thế theo phiên bản; chỉ mở quyền mới khi quyền cũ được dừng hoặc kiểm soát theo quyết định đã chấp thuận |
| Coi hủy đơn là hàng tự về tồn đạt | Kiện vẫn ở khu chờ hoặc ở đơn vị vận chuyển nhưng đã bị hứa cho đơn khác | Kiểm đếm, xác nhận vị trí và tình trạng; hàng đã xuất phải đi luồng hoàn và kiểm nhận trước khi tái khả dụng |
| Dùng một trạng thái hoàn tất cho kho, giao nhận và thu hộ | Xuất đủ bị hiểu là khách nhận đủ và tiền đã đối soát đủ | Theo dõi riêng lượng xuất theo bàn giao, lượng giao theo POD và tiền theo phiếu thu, bảng kê nộp |
| Sửa số lượng hàng để chữa lệch COD | Mất cả dấu hàng lẫn dấu tiền, không còn truy được trách nhiệm | Truy phiếu thu, bản lặp, người giữ và nộp tiền; tách tiền chưa thu khỏi thiếu nộp, chỉ sửa tồn khi có bằng chứng hàng tương ứng |

## Bài thực hành

Các bài độc lập, không cộng dồn số liệu. Dùng đơn vị và chính sách ghi trong từng đề; mọi điều kiện không được xác nhận phải được nêu là còn thiếu, không tự giả định đã đạt.

### Bài 1: Cách ly một phần đã giữ

Tại cùng kho, chủ hàng và SKU, tồn vật lý là 100 sản phẩm, tổng đang giữ là 60. Sau kiểm tra, tổng cách ly là 15, trong đó 8 sản phẩm thuộc phần đang giữ. Các phân loại có chứng cứ truy vết và không còn ràng buộc khác. Một đơn mới xin giữ 30 sản phẩm.

**Đầu ra:** tính lượng đủ điều kiện chưa giữ trước và sau đề nghị mới; kết luận riêng về điều kiện hàng; ghi hành động cần làm với 8 sản phẩm vừa giữ vừa cách ly và hai điều kiện còn cần kiểm tra trước cam kết xuất.

### Bài 2: Đủ tồn nhưng không đủ phương án xuất

Một đơn cần 30 cuốn, mỗi kiện bắt buộc 15 cuốn. Kho X có 20 cuốn đạt chưa giữ, năng lực xử lý còn 20; kho Y có 20 cuốn đạt chưa giữ, năng lực còn 10. Cho phép chia kho, nhưng không được chuyển hàng giữa hai kho trong thời gian còn lại. Mỗi kho phải đóng kiện nguyên. Không có nguồn hoặc năng lực bổ sung đã phê duyệt.

**Đầu ra:** lập bảng lượng tối đa có thể đóng thành kiện nguyên ở mỗi kho, kết luận có thể xác nhận xuất đủ 30 trước hạn hay không. Nếu doanh nghiệp cho giữ nguồn trước, phân biệt kết quả giữ với kết quả sẵn sàng thực hiện; chỉ ra quyết định nào cần được bổ sung để thay đổi kết luận.

### Bài 3: Bản tin trễ và tiền thu hộ

Đơn có hai kiện C1, C2, mỗi kiện 10 sản phẩm, COD dự kiến 200.000 đồng/kiện. Kho đã có bằng chứng bàn giao hợp lệ cả hai kiện và đã xuất 20 sản phẩm. C1 có POD hợp lệ và phiếu thu P1 là 200.000 đồng; C2 giao thất bại, chưa thu. Sau đó hệ thống nhận lại P1 lần thứ hai và nhận một lượt quét đóng C1 đã xảy ra trước bàn giao nhưng gửi chậm. Quỹ xác nhận nhận 190.000 đồng. Không có phí hoặc điều chỉnh khác được chấp thuận.

**Đầu ra:** nêu lượng đã xuất, lượng đã giao, số thu hợp lệ, số chưa thu và chênh lệch nộp tiền. Viết hai tiêu chí nghiệm thu, một cho P1 lặp và một cho lượt đóng đến trễ; kết luận có được khôi phục giữ hàng không.

### Bài 4: Hủy nhiệm vụ khi thiết bị ngoại tuyến

Đơn A cần 20 sản phẩm tại kho K; đã giữ 20 và phát hành nhiệm vụ T1 phiên bản 1 lấy đủ 20. Lúc 10:00, thiết bị D nhận nhiệm vụ rồi mất kết nối. Lúc 10:05 điều phối nhận yêu cầu hủy A; tới 10:06 chưa có xác nhận D đã nhận lệnh dừng. Đơn B đang chờ đúng 20 sản phẩm này, không có nguồn khác. Chính sách cho phép D tiếp tục lấy theo nhiệm vụ đã nhận khi ngoại tuyến, nhưng cấm tự bàn giao xuất khi chưa đối chiếu. Lúc 10:20 kết nối lại, D gửi sự kiện E1: đã lấy 12 lúc 10:03 và nhận lệnh dừng lúc 10:20; kiểm đếm xác nhận 12 ở khu chờ, 8 còn tại kệ. Sau đó E1 được gửi lại một lần. Trưởng ca có quyền cho nhập lại hàng đã lấy sau kiểm tra; cả 12 được kiểm đạt và xác nhận về kệ lúc 10:30. Giả định lịch và quy cách của B đều còn đáp ứng tại 10:30.

**Đầu ra:** lập quyết định tại 10:06, 10:20 và 10:30 về lượng đang bị chặn, lượng có thể cấp cho B và người phải xác nhận. Đề xuất tối thiểu ba trường nhật ký cần giữ và ba tiêu chí Given–When–Then cho ngoại tuyến, nhận sự kiện muộn và gửi lặp. Không được dùng mốc hệ thống nhận hủy để xóa hoạt động đã thực hiện.

<details>
<summary>Đáp án gợi ý cho 4 bài thực hành</summary>

1. **Bài 1:** `A = 100 - (60 + 15 - 8) = 33`; giữ thêm 30 để lại 3 sản phẩm đủ điều kiện chưa giữ. Xét riêng điều kiện hàng thì đủ, vì 8 trong phần giao chỉ bị loại một lần. Chặn lấy 8 sản phẩm ảnh hưởng trong giữ cũ, giao người xử lý nguồn thay thế hoặc điều chỉnh cam kết; còn 33 không có nghĩa các đơn cũ đều an toàn. Trước cam kết xuất phải kiểm tra thêm ít nhất năng lực theo hạn bàn giao và quy cách đóng kiện/đơn vị của đơn mới.

2. **Bài 2:** Bảng phương án hợp lệ theo giới hạn hiện tại:

   | Kho | Hàng đạt chưa giữ | Năng lực | Kiện nguyên tối đa | Lượng xuất tương ứng |
   |---|---:|---:|---:|---:|
   | X | 20 | 20 | 1 | 15 cuốn |
   | Y | 20 | 10 | 0 | 0 cuốn |

   Y chưa đủ năng lực cho một kiện 15. Tổng có thể xuất theo kiện nguyên chỉ là 15, không phải 30 dù tổng hàng đạt là 40 và tổng năng lực là 30. Có thể giữ nguồn có điều kiện theo chính sách nhưng phải chặn phát hành kế hoạch xuất đủ, chỉ rõ nút thắt ở Y. Không được coi 5 lẻ ở X và 10 ở Y là một kiện chung khi không có hoạt động chuyển hoặc gom được phép. Muốn đổi kết luận phải có quyết định nguồn lực hoặc phương án vận hành mới được phê duyệt, chẳng hạn tăng năng lực Y ít nhất 5 để có thể lấy 15 tại mỗi kho; đề hiện tại chưa cho phép coi điều đó đã xảy ra.

3. **Bài 3:** Đã xuất 20, đã giao 10 sản phẩm; thu hợp lệ 200.000, chưa thu 200.000 của C2, thiếu nộp `200.000 - 190.000 = 10.000 đồng`. Given P1 đã được ghi nhận, When nhận lại chính P1, Then tổng thu vẫn 200.000 và truy được lần gửi lại. Given C1 đã bàn giao hợp lệ, When nhận lượt đóng trước đó gửi chậm, Then bổ sung lịch sử nhưng không làm lùi trạng thái, không tăng tồn và không khôi phục giữ. Bản tin lặp không tạo nghiệp vụ mới; C2 vẫn trong luồng giao nhận, chỉ được xem xét trở lại tồn sau luồng hoàn và kiểm nhận phù hợp.

4. **Bài 4:**

   | Mốc | Quyết định về A và quyền thực hiện | Khả năng cấp cho B và người xác nhận |
   |---|---|---|
   | 10:06 | Khoanh 20, yêu cầu dừng T1 nhưng chưa kết luận đã dừng; không ghi là chưa lấy | Chưa cấp phần nào từ 20 này cho B; điều phối phối hợp D/trưởng ca xác minh vì D còn quyền ngoại tuyến |
   | 10:20 | Sau xác nhận T1 đã dừng và kiểm đếm: 12 ở khu chờ tiếp tục bị chặn chờ kiểm tra; 8 tại kệ có thể giải phóng theo quyết định hủy | Xét riêng nguồn hàng, có thể giữ tối đa 8 cho B sau xác nhận dừng và giải phóng; chưa cam kết lịch sớm hơn 10:30; 12 chưa sẵn sàng cấp mới |
   | 10:30 | Trưởng ca xác nhận 12 đạt, về kệ, quyền T1 đã dừng; hoàn tất giải phóng phần còn lại | Nguồn có thể cấp B tổng cộng 20; nếu đã giữ 8 thì chỉ giữ bổ sung 12, không giữ thêm 20 lần nữa |

   Nhật ký cần ít nhất mã E1 và quan hệ bản gửi lặp; T1/phiên bản/thiết bị D; thời điểm xảy ra 10:03 và tiếp nhận 10:20; lượng 12, nguồn và khu chờ; bằng chứng dừng 10:20 cùng xác nhận kiểm đếm/kiểm đạt 10:30. Giữ các mốc này để giải thích tại sao hủy ở máy chủ không có nghĩa nhân viên chưa lấy.

   - Given D còn nhiệm vụ ngoại tuyến và chưa xác nhận dừng, When hủy A lúc 10:05, Then không cấp cùng 20 cho B chỉ vì máy chủ chưa thấy xác nhận lấy.
   - Given lệnh hủy đã được tiếp nhận trước E1, When E1 cho thấy đã lấy 12 lúc 10:03 và được kiểm đếm xác nhận, Then ghi nhận thực tế, chặn 12 ở khu chờ và xử lý thu hồi; không xóa E1 theo thứ tự nhận bản tin.
   - Given E1 đã tác động lượng một lần, When nhận lại E1, Then lượng đã lấy vẫn 12, không thành 24 và không giải phóng thêm nguồn. B có tối đa 20 từ tập hàng này sau đối chiếu, không phải 32.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao “đã giữ đủ” vẫn chưa đủ căn cứ xác nhận “sẵn sàng xuất đúng hạn”?
2. Khi nào công thức `Q - B - R` cho kết quả sai dù từng số Q, B và R đều đúng?
3. Giữ ở cấp kho khác giữ tới lô hoặc vị trí như thế nào đối với quyền lựa chọn hàng của nhân viên?
4. Vì sao hết hạn giữ không được tự động giải phóng phần hàng có nhiệm vụ đang ngoại tuyến?
5. Một sự kiện đóng kiện đến sau sự kiện bàn giao có nhất thiết bị từ chối không? Cần kiểm tra điều gì trước khi bổ sung lịch sử?
6. Khác nhau thế nào giữa tiền COD chưa thu của kiện giao thất bại và tiền đã thu nhưng thiếu khi nộp? Hai khoản này có làm phát sinh quyền giữ hàng mới không?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. Giữ bảo vệ nguồn, còn xuất đúng hạn cần năng lực, quy cách kiện, lịch và cửa sổ hãng nhận. Một kho có đủ hàng nhưng không còn ca xử lý vẫn không hoàn thành được lời hứa xuất.
2. Sai khi B và R giao nhau, vì phần giao bị trừ hai lần; phải tính hợp hai nhóm theo chứng cứ. Cũng sai nếu trường Q hoặc số dư đầu vào đã loại B/R trước đó mà người phân tích tiếp tục trừ lại.
3. Giữ cấp kho chưa khẳng định đã chọn vị trí hoặc lô cụ thể; nhân viên có thể còn quyền chọn chi tiết theo quy tắc lấy. Giữ chi tiết tới lô/vị trí buộc lựa chọn hẹp hơn; mọi thay thế phải đúng quyền, không tự lấy lô khác chỉ vì cùng SKU.
4. Thiết bị có thể đã thực hiện nhưng chưa gửi xác nhận. Giải phóng theo sự im lặng sẽ trao quyền sử dụng trùng; phải xác minh quyền dừng, lượng và vị trí vật lý trước khi cấp lại.
5. Không nhất thiết: sự kiện có thể xảy ra trước nhưng truyền chậm. Cần đối chiếu mã nghiệp vụ, kiện, lượng, thời điểm xảy ra/tiếp nhận và chứng cứ nhất quán; nếu hợp lệ thì bổ sung lịch sử mà không lùi trạng thái hoặc khôi phục giữ. Trường hợp mâu thuẫn phải chờ xác minh, không chỉ sắp theo giờ khai báo.
6. Chưa thu là nghĩa vụ thu còn mở theo lần giao/kiện; thiếu nộp là chênh lệch giữa khoản đã thu hợp lệ với tiền quỹ nhận. Trách nhiệm và bằng chứng khác nhau nên không gộp; cả hai không tự mở quyền giữ hoặc xuất lại hàng đã bàn giao.

</details>

## Checklist nghiệm thu

- [ ] Xác định đúng chủ hàng, SKU, đơn vị và kho của từng phần nhu cầu; không cộng nhầm các phạm vi tồn.
- [ ] Chốt rõ Q có bao gồm hàng đang lấy/chờ bàn giao không và mốc nào làm giảm Q.
- [ ] Đối chiếu phần giao giữa cách ly và giữ bằng chứng cứ; không trừ lặp phần đã lấy trong ràng buộc.
- [ ] Ghi riêng nguồn hiện hữu đủ điều kiện với nguồn nhập dự kiến hoặc hàng hoàn chưa kiểm nhận.
- [ ] Kiểm tra mỗi kho đáp ứng quy cách kiện, năng lực và thời điểm hãng chấp nhận bàn giao trước khi mở nhiệm vụ.
- [ ] Thể hiện đồng thời lượng đã giữ, lượng còn thiếu và phần giữ có điều kiện; không dùng một nhãn đủ cho cả đơn.
- [ ] Với thay nguồn, chứng minh tổng quyền lấy không tăng và phiên bản nhiệm vụ cũ không được tiếp tục lấy phần đã chuyển.
- [ ] Với hủy/hết hạn khi ngoại tuyến, có xác nhận dừng và kiểm đếm trước khi cấp lại phần tranh chấp.
- [ ] Thử gửi lặp và gửi sai thứ tự; lượng lũy kế không tác động hai lần, trạng thái không lùi và lịch sử vẫn truy được.
- [ ] Chỉ tiêu dùng giữ theo lượng bàn giao được chấp nhận, không theo bảng kê dự kiến; kiện chưa nhận có vị trí và trách nhiệm rõ.
- [ ] Đối chiếu xuất kho, POD theo kiện và COD riêng; tách chưa thu với thiếu nộp, không sửa tồn để cân tiền.
- [ ] Kiểm tra bảo toàn sau xử lý: tồn còn, lượng xuất, các ràng buộc cũ và phần cách ly đều có nguồn chứng minh.

## Kết luận

Giữ hàng đáng tin cậy phải trả lời đồng thời ba câu hỏi: **nguồn nào, bao nhiêu, và có thực hiện kịp tại kho đó hay không**. Khi điều kiện thay đổi, phải thay cả phân bổ và quyền thực hiện, giữ lại lịch sử để không có hai bên cùng dùng một phần nhu cầu. Nhật ký quét mã, danh sách kiện bàn giao, bằng chứng giao hàng và bảng kê COD giúp nối các mốc nghiệp vụ, nhưng mỗi loại chứng cứ chỉ xác nhận đúng công đoạn của nó. Không lấy một trạng thái tổng để thay cho việc kiểm soát hàng, trách nhiệm và tiền ở từng chặng.

## Tài liệu tham khảo

- [Oracle Fusion Cloud SCM — Overview of Reservations and Picks](https://docs.oracle.com/en/cloud/saas/supply-chain-and-manufacturing/25c/famml/overview-of-reservations-and-picks.html): tra cứu sự khác biệt giữa liên kết giữ nguồn cho nhu cầu và chỉ thị di chuyển hàng, cùng giới hạn dùng hàng đã giữ cho nhu cầu khác.
- [Microsoft Dynamics 365 — Reservations in Warehouse management](https://learn.microsoft.com/en-us/dynamics365/supply-chain/warehousing/reservations-in-warehouse-management): tra cứu phân cấp giữ theo các chiều tồn và khả năng xác định chi tiết vị trí ở giai đoạn sau; không xem cấu hình của sản phẩm là chính sách bắt buộc cho mọi kho.
- [Microsoft Dynamics 365 — Reserve inventory quantities](https://learn.microsoft.com/en-us/dynamics365/supply-chain/inventory/reserve-inventory-quantities): tra cứu lựa chọn giữ hàng hiện hữu hoặc hàng đã đặt chưa nhận, cùng các chính sách chọn nguồn; giúp phân biệt bảo vệ nguồn với cho phép lấy thực tế.
- [GS1 — EPCIS Standard 2.0](https://ref.gs1.org/standards/epcis/): tra cứu ngữ nghĩa sự kiện truy vết và các trường thời gian sự kiện/thời gian ghi nhận để đối chiếu quét mã đến chậm. Chuẩn hỗ trợ mô tả bằng chứng; quyền hủy, ngưỡng ngoại tuyến và trách nhiệm COD vẫn cần chính sách dịch vụ riêng.
