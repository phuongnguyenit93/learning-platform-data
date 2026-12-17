# Tính số quà được nhận theo số lượng và bậc điều kiện

> **Trọng tâm bài học:** Tính đúng quyền quà theo số lượng hàng mua hợp lệ, ý nghĩa của bảng bậc và hạn mức, rồi đối chiếu riêng với quà đã giữ chỗ hoặc đã giao. **Nguyên tắc cốt lõi:** Cùng một ý định đặt hoặc hồ sơ trả được gửi lại không được sinh quyền hay khoản hoàn lặp; khi hủy hoặc trả một phần, chỉ điều chỉnh phần chênh lệch theo từng SKU và chính sách đã chốt, không tự suy tiền hoàn từ giá niêm yết quà.

## Mục tiêu học tập

- Phân biệt và tính được kết quả của bốn cơ chế: bậc cao nhất, lặp định mức, lặp khối tối đa và cộng phần quà tăng thêm.
- Xác định đúng lượng đóng góp của từng dòng hàng mua, đơn vị xét ngưỡng và phạm vi cộng gộp, không tính dòng quà vào điều kiện.
- Thiết kế kết quả quyền quà theo từng SKU, có căn cứ phiên bản giỏ, chính sách, hạn mức và trạng thái cam kết tồn.
- Tính lượng cần giao thêm hoặc thu hồi khi đơn hạ bậc, đồng thời xác định tiền hàng được xét hoàn mà không hoàn hoặc khấu trừ giá quà sai căn cứ.
- Viết tiêu chí nghiệm thu cho ngưỡng bằng, quà hoặc hàng mua cuối cùng, yêu cầu đặt/trả gửi lại và thanh toán sau hết hạn giữ.

## 1. Bài toán: một giỏ hàng được nhận chính xác bao nhiêu quà?

Thông báo “mua từ 3 sản phẩm nhận quà” chưa đủ để tính quà cho giỏ có 7 sản phẩm. Cần biết đó là một lần nhận quà, hai lần đạt điều kiện, hay bậc quà riêng dành cho khách mua từ 6 sản phẩm. Nếu giỏ có hai dòng cùng sản phẩm, một dòng là quà và một dòng bị hủy, con số 7 trên màn hình cũng chưa chắc là số lượng dùng xét ưu đãi.

Trong thương mại điện tử, **quyền nhận quà** là kết quả tính theo một phiên bản chính sách và một tập dòng hàng hợp lệ. Quyền này khác với số quà đang có trong kho, số quà khách đã chọn, số quà đã giữ chỗ và số quà đã giao. Phân biệt các con số đó giúp tránh ba lỗi ảnh hưởng trực tiếp đến khách hàng:

- Giỏ báo được nhận nhiều quà hơn số hệ thống có thể cam kết khi đặt hàng.
- Gửi lại yêu cầu tạo đơn làm phát sinh thêm một bộ quà.
- Khách chỉ giữ một phần hàng nhưng vẫn giữ toàn bộ quà của bậc cũ, hoặc bị thu hồi quà dù vẫn đạt bậc còn lại.

Kết quả phân tích không chỉ là một số tổng. Nếu ưu đãi gồm gói trà mẫu và cốc, cần kết quả theo từng loại: `2 gói trà mẫu + 1 cốc`, không phải `3 quà`. Hai gói trà mẫu không mặc nhiên đổi thành hai cốc.

Bài này tập trung vào phép tính số quà từ số lượng hàng mua, cách áp dụng bậc điều kiện và cách bảo toàn kết quả qua giỏ hàng, đặt hàng, hủy, giao và trả một phần. Những chính sách trong ví dụ là **giả định của bài học**, không phải quy định mặc định của mọi sàn hoặc doanh nghiệp.

## 2. Chuẩn hóa số lượng được dùng xét điều kiện

### 2.1. Đếm đúng hàng mua, không đếm tất cả dòng trong giỏ

Một dòng chỉ đóng góp vào số lượng xét điều kiện khi thỏa toàn bộ tiêu chí của chương trình. Tiêu chí thường gồm mã hàng hoặc nhóm hàng, biến thể, kênh mua, thời gian, loại khách và vai trò của dòng.

Với chương trình tính theo đơn vị sản phẩm:

```text
Q = tổng số lượng hợp lệ của các dòng hàng mua thuộc nhóm xét điều kiện

Không cộng:
- dòng quà sinh ra bởi chương trình;
- hàng ngoài nhóm xét điều kiện;
- số lượng đã hủy hoặc đã trả được chấp nhận khi tính lại;
- số lượng không còn thuộc phạm vi giao dịch đang xét.
```

`Q` cần mang một đơn vị rõ ràng. “Số lượng” có thể là cái, hộp, lốc hoặc đơn vị quy đổi. Không thể cộng một hộp sáu gói như sáu sản phẩm chỉ vì tên hàng có chữ “6”, trừ khi chính sách quy định quy đổi như vậy. Bảng quy đổi phải là dữ liệu của chính sách, không được suy từ tên hiển thị.

| Câu hỏi cần chốt | Ví dụ câu trả lời có thể triển khai |
|---|---|
| Cộng gộp ở đâu? | Cộng các dòng hàng mua hợp lệ trong cùng một giỏ; không cộng sang giỏ khác |
| Có cộng biến thể khác nhau? | Có, nếu cả hai biến thể thuộc cùng nhóm hàng của chương trình |
| Hàng đóng gói được đếm thế nào? | Một hộp SKU A là một đơn vị xét điều kiện; không bung thành số gói bên trong |
| Dòng do ưu đãi khác tặng có được đếm? | Không, dù mã hàng đó cũng thuộc nhóm hàng đủ điều kiện |
| Hàng giảm giá có được đếm? | Có trong ví dụ này, miễn còn là hàng mua hợp lệ; chương trình khác có thể loại trừ |
| Khi giỏ đổi số lượng? | Tính lại trên phiên bản giỏ mới; kết quả giỏ cũ hết hiệu lực |
| Sau khi đặt hàng? | Tính điều chỉnh trên số lượng hàng mua còn giữ lại, theo chính sách đã chốt cho đơn |

Nếu cùng SKU xuất hiện ở hai dòng do khác cá nhân hóa, giá hoặc điểm giao, việc có cộng gộp phải dựa trên phạm vi ưu đãi. Không được để kết quả thay đổi chỉ vì giao diện gộp hoặc tách dòng.

### 2.2. Tách đếm số lượng khỏi xác định giá phải trả

Một sản phẩm giá cao không tự đóng góp nhiều “đơn vị” hơn sản phẩm giá thấp. Nếu chương trình nói “mua 6 sản phẩm”, giỏ gồm 6 đơn vị hợp lệ đạt ngưỡng dù tổng tiền thấp hơn giỏ chỉ có 5 đơn vị đắt tiền. Nếu doanh nghiệp muốn yêu cầu đồng thời “từ 6 sản phẩm và từ 800.000 đồng”, đó là **hai điều kiện** phải biểu diễn riêng.

Dòng quà có thể có giá bán phải trả bằng 0 nhưng vẫn chiếm tồn kho, có trạng thái giao nhận và có thể cần thu hồi khi trả hàng. Ngược lại, một dòng hàng mua được giảm về 0 bởi chương trình khác không đương nhiên là “dòng quà” của chương trình này. Cần chốt quy tắc xét theo vai trò dòng, theo số tiền thực trả hay cả hai.

### 2.3. Quy ước biên và làm tròn

Trong các ví dụ bên dưới, số lượng là số nguyên không âm. “Từ 3” nghĩa là `Q >= 3`; `Q = 3` phải đạt. Không làm tròn 2 thành 3 để vượt ngưỡng.

Với hàng bán theo trọng lượng, cần quyết định có cho phép số lượng thập phân không, độ chính xác và cách quy đổi trước khi xét ngưỡng. Ví dụ ngưỡng 3 kg phải được so với số lượng theo cùng đơn vị kg hoặc gam đã chuẩn hóa, không so chuỗi “2,999” với “3”. Không áp dụng công thức đếm quà theo cái cho hàng cân nếu doanh nghiệp chưa xác nhận đơn vị xét điều kiện.

## 3. Bốn cách hiểu khác nhau của “quà theo bậc”

Đầu tiên phải xác định bảng bậc đang biểu diễn **tổng quyền ở bậc đó** hay **phần quà cộng thêm tại bậc đó**. Đây là điểm phân biệt quan trọng nhất.

Dùng bảng minh họa sau; `S` là gói trà mẫu, `C` là cốc:

| Ngưỡng số lượng `t` | Số gói S ghi tại bậc | Số cốc C ghi tại bậc |
|---:|---:|---:|
| 3 | 1 | 0 |
| 6 | 2 | 1 |
| 10 | 4 | 1 |

Bảng chưa nói được kết quả nếu chưa chọn một trong các cơ chế dưới đây.

### 3.1. Bậc cao nhất, chỉ nhận một lần

Tìm bậc có ngưỡng cao nhất không vượt quá `Q`. Nhận **toàn bộ tổng quyền của bậc đó**, không cộng thêm các bậc thấp hơn.

```text
k = bậc có ngưỡng lớn nhất thỏa t[k] <= Q
E(Q) = G[k]
Nếu không có bậc thỏa: E(Q) = (0 S, 0 C)
```

`G[k]` là cặp số lượng quà của bậc `k`. Theo cơ chế này:

| Q | Bậc được chọn | Quyền quà E(Q) |
|---:|---:|---|
| 2 | Không có | 0 S, 0 C |
| 3 | 3 | 1 S, 0 C |
| 5 | 3 | 1 S, 0 C |
| 6 | 6 | 2 S, 1 C |
| 9 | 6 | 2 S, 1 C |
| 10 | 10 | 4 S, 1 C |
| 17 | 10 | 4 S, 1 C |

Mua vượt ngưỡng cao nhất không phát sinh thêm quà nếu chính sách là “một lần theo bậc cao nhất”. Với `Q = 10`, kết quả không phải `1 + 2 + 4 = 7` gói S.

### 3.2. Lặp theo một định mức

Nếu chính sách là “cứ mỗi 3 sản phẩm nhận 1 S”, số lần đạt là thương nguyên:

```text
L = floor(Q / 3)
E(Q) = L gói S
```

`Q = 7` cho `2 S`, dư một đơn vị hàng mua chưa tạo thêm lượt. Đây không phải cách áp dụng bảng bậc ở trên. Nó là một chính sách khác, không có cốc C nếu chính sách không nói tới cốc.

Cần phân biệt “mua từ 3” với “cứ mỗi 3”. Chỉ từ “từ” không đủ căn cứ kết luận ưu đãi được lặp.

### 3.3. Lặp theo khối bậc tối đa rồi xét phần dư

Một chương trình có thể quy định mỗi khối 10 đơn vị nhận gói quà bậc 10, phần dư tiếp tục xét bậc cao nhất. Phải ghi rõ cơ chế này vì nó không tự phát sinh từ bảng bậc.

```text
B = floor(Q / 10)
R = Q mod 10
E(Q) = B × G[10] + E_bậc_cao_nhất(R)
```

Với `Q = 17`:

- Một khối 10 nhận `4 S + 1 C`.
- Phần dư 7 nhận quyền bậc 6 là `2 S + 1 C`.
- Tổng quyền là `6 S + 2 C`.

Với `Q = 20`, hai khối đủ 10 cho `8 S + 2 C`, phần dư 0 không có quà. Không được vừa tính hai khối 10, vừa tiếp tục tính thêm bậc 6 và bậc 3 cho toàn bộ 20 đơn vị.

### 3.4. Cộng dồn quà tăng thêm khi vượt từng mốc

Nếu bảng ghi **quà cộng thêm**, mỗi mốc đã vượt đóng góp một phần riêng:

```text
E(Q) = tổng G_tăng_thêm[j] của mọi bậc có t[j] <= Q
```

Giả sử dùng đúng các con số trong bảng làm phần tăng thêm, `Q = 10` sẽ nhận:

```text
S = 1 + 2 + 4 = 7
C = 0 + 1 + 1 = 2
```

Đây là kết quả hợp lệ **chỉ khi** doanh nghiệp thực sự định nghĩa từng dòng là quà tăng thêm. Nếu muốn tổng quyền tại các mốc vẫn lần lượt là `(1,0)`, `(2,1)`, `(4,1)`, bảng phần tăng thêm phải là `(1,0)`, `(1,1)`, `(2,0)`.

**Không lấy một bảng tổng quyền rồi cộng dồn như bảng phần tăng thêm.** Cùng một ngưỡng và cùng con số nhưng khác ý nghĩa sẽ làm chi phí quà và quyền lợi khách khác hẳn.

## 4. Ví dụ hoàn chỉnh: tính và thực hiện quyền theo bậc cao nhất

### 4.1. Chính sách giả định P1

Cửa hàng áp dụng phiên bản P1 cho đơn được xác nhận trong thời gian chương trình. Các giả định đã chốt:

- Hàng mua SKU A và B thuộc cùng nhóm hợp lệ; cộng gộp số lượng A và B trong một đơn.
- Mỗi đơn vị A hoặc B đóng góp một đơn vị xét điều kiện. SKU X không tham gia.
- Dòng quà không bao giờ tạo thêm điều kiện nhận quà.
- Dùng bảng ở mục 3 theo cách **bậc cao nhất, một lần trên mỗi đơn**, không lặp.
- Quà là đúng SKU S và C; không chọn thay thế. Không tính phí mua quà.
- Không áp dụng mã giảm giá, phí quà hay phân bổ giá bán sang quà trong ví dụ này.
- Phí vận chuyển của đơn mẫu là 40.000 đồng, không đổi vì số quà ở các bậc này. Đây là giả định riêng, không phải quy tắc chung.
- Chỉ xác nhận cam kết quà khi giữ chỗ được toàn bộ hàng mua và quà cần giao. Khi kho thiếu, không tự ý giảm quyền hoặc đổi quà.
- Nếu hủy hoặc trả một phần, tính lại quyền trên hàng mua còn giữ lại theo P1. Quà đã giao vượt quyền mới phải được xử lý theo chính sách trả quà ở mục 8.

### 4.2. Giỏ hàng ban đầu

| Dòng | Vai trò | Số lượng | Đơn giá phải trả | Thành tiền | Đóng góp Q |
|---|---|---:|---:|---:|---:|
| L1, SKU A | Hàng mua hợp lệ | 4 | 100.000 | 400.000 | 4 |
| L2, SKU B | Hàng mua hợp lệ | 3 | 150.000 | 450.000 | 3 |
| L3, SKU X | Hàng mua ngoài chương trình | 2 | 80.000 | 160.000 | 0 |

Tính theo thứ tự:

```text
Q = 4 + 3 = 7
Bậc cao nhất <= 7 là bậc 6
Quyền quà = 2 S + 1 C
Tiền hàng mua = 400.000 + 450.000 + 160.000 = 1.010.000 đồng
Tiền mua quà = 0 đồng
Tổng phải trả = 1.010.000 + 40.000 = 1.050.000 đồng
```

Các dòng quà được biểu diễn riêng với số lượng S bằng 2 và C bằng 1. Không cộng ba đơn vị quà trở lại `Q` thành 10. Nếu làm vậy, quà sẽ tự đẩy giỏ lên bậc cao hơn và tạo kết quả sai.

### 4.3. Các thay đổi trước khi xác nhận đơn

| Thay đổi độc lập so với giỏ ban đầu | Q mới | Quyền quà mới | Giải thích |
|---|---:|---|---|
| Thêm 3 A | 10 | 4 S, 1 C | Lên đúng ngưỡng 10 |
| Bớt 2 A | 5 | 1 S, 0 C | Xuống bậc 3 |
| Thêm 10 X | 7 | 2 S, 1 C | X không thuộc nhóm hợp lệ |
| Tách L1 thành hai dòng A, mỗi dòng 2 | 7 | 2 S, 1 C | Vẫn cùng phạm vi cộng gộp |
| Bỏ toàn bộ 3 B | 4 | 1 S, 0 C | Chỉ còn 4 A hợp lệ |

Các hàng trên là các ca riêng, không nối tiếp nhau. Sau mỗi lần sửa giỏ, giá và quyền quà phải cùng tham chiếu một phiên bản giỏ. Không giữ dòng cốc cũ khi số lượng mới chỉ đạt bậc 3.

### 4.4. Sản phẩm đầu-cuối: sổ quyết định cho đơn G7

Chọn **giỏ ban đầu ở mục 4.2**, không áp dụng các thay đổi độc lập ở mục 4.3. Giỏ phiên bản 12 có đủ tồn cho `4 A + 3 B + 2 X + 2 S + 1 C`; mã ý định đặt là I-G7. Toàn bộ hàng được thanh toán và giao đủ, sau đó khách trả hai A qua hồ sơ R-A2 theo chính sách mục 8. Trong ca này, quà vượt quyền chỉ được coi là thu hồi sau khi cửa hàng tiếp nhận hợp lệ; giá tham chiếu quà không tạo khoản tiền phải thu.

| Mốc và căn cứ | Quyền theo P1 | Quà giữ chỗ chưa giao | Quà khách đang giữ sau thu hồi hợp lệ | Kết quả đơn và tiền |
|---|---|---|---|---|
| Xem giỏ v12, Q = 7 | 2 S, 1 C | 0 S, 0 C | 0 S, 0 C | Báo dự kiến 1.050.000đ; chưa có cam kết tồn |
| I-G7 xác nhận, giữ đủ hàng mua và quà | 2 S, 1 C | 2 S, 1 C | 0 S, 0 C | Tạo đúng một đơn G7, chốt P1 và v12; số phải trả 1.050.000đ |
| Nhận tiền rồi giao đủ G7 | 2 S, 1 C | 0 S, 0 C | 2 S, 1 C | Ghi nhận đã trả 1.050.000đ; không cộng thêm giá quà |
| R-A2 chấp nhận trả hai A; chưa nhận lại quà | 1 S, 0 C, vì Q còn 5 | 0 S, 0 C | 2 S, 1 C | Đánh dấu vượt quyền 1 S, 1 C; phần tiền hàng xét hoàn 200.000đ còn chờ xử lý quà |
| Tiếp nhận hợp lệ 1 S, 1 C cho R-A2 | 1 S, 0 C | 0 S, 0 C | 1 S, 0 C | Duyệt hoàn một lần 200.000đ, không hoàn phí 40.000đ theo giả định P1 |
| Nhận lại I-G7 hoặc R-A2 với đúng nội dung | Giữ kết quả hiện hành | Không tạo giữ chỗ mới | Không thu hồi thêm | Trả kết quả của đúng đơn/hồ sơ; không tạo đơn hoặc khoản hoàn thứ hai |

Sổ này là đầu ra nghiệp vụ có thể dùng đối chiếu cùng dữ liệu đóng góp từng dòng và bảng P1: trước trả là `L1:4, L2:3, L3:0`; sau trả hai A là `L1:2, L2:3, L3:0`. Lượng A khách giữ còn 2, B còn 3 và X còn 2. Chênh lệch quyền được xử lý bằng quà thực nhận lại, không bằng cách sửa lịch sử đã giao thành chưa từng giao. **Duyệt hoàn** và **đã chuyển tiền hoàn thành công** là hai trạng thái khác nhau; nếu bước chuyển tiền còn chờ, phản hồi phải nêu đúng trạng thái, không khẳng định khách đã nhận tiền.

### 4.5. Vì sao chọn cách thiết kế này?

1. **Lưu cơ chế “tổng quyền bậc cao nhất” cùng bảng:** giúp Q bằng 7 chỉ cho `2 S + 1 C`, không bị cộng thêm bậc 3; riêng tên bảng hoặc ba ngưỡng không đủ xác định phép tính.
2. **Chốt phiên bản giỏ và P1 tại mốc giữ đủ:** số phải trả, hàng mua và quà xuất phát từ cùng một căn cứ. Bảng đang chạy đổi sang P2 không được làm mất quyền P1 của đơn đã cam kết.
3. **Đối chiếu theo SKU và trạng thái thực hiện:** giữ chỗ, đã giao và thu hồi là ba việc khác nhau. Cách này giữ lại đúng một S cho khách và không tạo tồn có thể bán từ quà chưa nhận lại.
4. **Tách hồ sơ điều chỉnh khỏi giá tham chiếu quà:** hai A có phần tiền thực trả 200.000đ; thu hồi 1 S, 1 C hoàn tất nghĩa vụ quà nhưng không biến giá niêm yết của chúng thành khoản hoàn hoặc khấu trừ ngầm. Mã ý định và mã trả hàng bảo vệ cả số quà lẫn tiền khỏi ghi nhận lặp.

### 4.6. Tiêu chí Given–When–Then cho sản phẩm mẫu và nhánh biên

| Mã | Given — đã có | When — phát sinh | Then — kết quả bắt buộc |
|---|---|---|---|
| G7-1 | Giỏ v12 có 4 A, 3 B, 2 X, P1 hiệu lực và đủ tồn | Xác nhận I-G7 | Một G7 có Q = 7, quyền 2 S, 1 C, một tập giữ chỗ đúng hàng mua và quà; phải trả 1.050.000đ |
| G7-2 | I-G7 đã thành công nhưng phản hồi bị mất | Gửi lại I-G7 với cùng v12 và nội dung | Trả lại G7 hoặc trạng thái hiện hành; không giữ thêm quà, không sinh đơn hoặc lượt hạn mức mới |
| G7-3 | I-G7 đã gắn với v12 | Dùng I-G7 cho giỏ mới Q = 10 | Báo xung đột nội dung; không sửa G7 lên bậc 10 bằng mã cũ |
| G7-4 | G7 đã giao đủ, R-A2 hợp lệ trả hai A | Chấp nhận lượng trả | Q còn 5; quyền còn 1 S, 0 C; chỉ cần xử lý 1 S và 1 C vượt quyền, không thu hồi cả hai S |
| G7-5 | R-A2 có phần tiền hàng xét hoàn 200.000đ và đã tiếp nhận đủ quà vượt quyền | Duyệt hoàn rồi nhận lại cùng yêu cầu R-A2 | Có đúng một kết quả duyệt hoàn 200.000đ; số lượng còn giữ không giảm thêm và không tạo khoản hoàn thứ hai |
| G7-6 | Hai giỏ đều đạt bậc 6 nhưng chỉ còn một C khả dụng | Cùng xác nhận, một giỏ giữ C thành công | Tối đa một đơn được cam kết đủ quà; giỏ còn lại nhận phản hồi thiếu quà, không bị âm thầm hạ bậc |
| G7-7 | Chỗ giữ quà của một đơn chờ thanh toán đã hết hạn và được giải phóng | Nhận thông báo thanh toán thành công đến muộn | Kiểm tra tái giữ trước khi cam kết tiếp; nếu không đủ thì vào luồng ngoại lệ đã công bố, không hứa giao vượt tồn |

Các ca G7-6 và G7-7 là **nhánh ngoại lệ độc lập**, không cộng tồn hoặc tiền của chúng vào lịch sử G7 chính. Riêng G7-4 đến G7-5 là diễn tiến nối tiếp của cùng hồ sơ R-A2, nên lần sau phải dùng số lượng còn giữ và trạng thái xử lý mới nhất.

## 5. Nhiều điều kiện, hạn mức và quyền cộng hưởng

### 5.1. Phân biệt cộng nhóm với điều kiện đồng thời

Hai phát biểu sau không tương đương:

1. “Mua tổng cộng 3 sản phẩm bất kỳ trong A hoặc B”: `q_A + q_B >= 3`.
2. “Mua ít nhất 2 A và 1 B”: phải đồng thời có `q_A >= 2` và `q_B >= 1`.

Nếu cơ chế thứ hai cho phép lặp, số bộ điều kiện có thể là:

```text
L = min(floor(q_A / 2), floor(q_B / 1))
```

Ví dụ `q_A = 5`, `q_B = 2` tạo được hai bộ điều kiện, không phải ba. Dư một A nhưng không còn đủ cặp `2 A + 1 B` tiếp theo. Không lấy tổng 7 rồi chia 3 nếu doanh nghiệp yêu cầu đúng thành phần.

Nếu một SKU có thể thuộc nhiều nhóm điều kiện, phải quy định một đơn vị được dùng cho nhiều nhóm hay chỉ được gán cho một nhóm. Không để cùng một sản phẩm vừa thỏa vai trò A vừa thỏa vai trò B trong một bộ cần hai mặt hàng khác nhau.

### 5.2. Hạn mức đặt ở đâu sẽ làm kết quả khác nhau

Cần ghi rõ giới hạn áp dụng cho **lượt nhận**, **số đơn**, **số đơn vị quà của từng SKU** hay **toàn chiến dịch**.

| Loại hạn mức | Cách hiểu cụ thể | Không được suy ra |
|---|---|---|
| Tối đa hai lượt trên một đơn | Tính số lượt hợp lệ rồi giới hạn ở 2 trước khi nhân bộ quà | Không phải tối đa hai đơn vị quà nếu mỗi lượt gồm ba món |
| Tối đa một đơn có quà trên mỗi khách | Cần kiểm tra quyền đã giữ hoặc đã dùng ở đơn khác | Không phải một lượt trong từng giỏ |
| Tối đa hai S trên mỗi đơn | Giới hạn riêng lượng S theo quy tắc đã công bố | Không tự cắt C hay coi cả bộ là hai món |
| Ngân sách 1.000 lượt toàn chiến dịch | Mỗi cam kết phải chiếm một lượt theo cơ chế đồng thời | Không đồng nghĩa kho vật lý chỉ có 1.000 sản phẩm |
| Hết quà thì dừng | Có điểm xác nhận quyền theo tồn khả dụng | Không được dùng như phép cắt giảm âm thầm sau khi đã cam kết |

Trong bài toán có nhiều hạn mức, thứ tự áp dụng phải được thể hiện bằng ví dụ. Chẳng hạn ưu đãi “cứ mỗi 3 sản phẩm nhận 1 S, tối đa 2 S/đơn” cho `Q = 10` quyền tối đa là `min(floor(10/3), 2) = 2 S`. Hạn mức này thuộc chính sách; số quà còn lại trong kho là ràng buộc thực hiện riêng.

### 5.3. Cùng hàng mua tham gia nhiều chương trình

Một giỏ có thể đồng thời đạt chương trình quà theo số lượng và mã giảm giá. Phải xác định:

- Hai chương trình có được dùng chung không?
- Cùng đơn vị hàng mua có được xét cho cả hai không?
- Nếu chương trình loại trừ nhau, chọn theo khách, theo ưu tiên hay theo lợi ích đã định nghĩa?
- Dòng quà từ chương trình thứ nhất có bị chương trình thứ hai tính nhầm là hàng mua không?

Nếu cho phép cộng hưởng, mỗi quyền quà vẫn cần liên kết với chương trình sinh ra nó. Hai chương trình cùng tặng SKU S có thể hiển thị gộp cho dễ đọc, nhưng phải giữ được hai nguồn quyền để hủy một chương trình không xóa nhầm toàn bộ S.

Không dùng “chọn ưu đãi tốt nhất” làm quy tắc tính nếu chưa có cách so sánh. Một cốc và hai gói mẫu không có thứ tự lợi ích khách quan nếu doanh nghiệp chưa quy định hoặc khách chưa chọn.

## 6. Mô hình kết quả: quyền, lựa chọn và cam kết không phải một con số

### 6.1. Kết quả tối thiểu cần giải thích được

Đối với giỏ mẫu, bản kết quả có thể được diễn giải như sau:

| Thành phần | Giá trị minh họa | Ý nghĩa |
|---|---|---|
| Chương trình và phiên bản | GIFT-P1, phiên bản 1 | Xác định đúng bảng bậc và điều kiện |
| Phạm vi | Đơn hàng hiện tại | Không cộng sang đơn khác |
| Phiên bản giỏ dùng tính | 12 | Kết quả không dùng cho giỏ phiên bản 13 |
| Đơn vị xét điều kiện | Đơn vị sản phẩm hợp lệ | A và B cùng đơn vị |
| Chi tiết đóng góp | L1: 4, L2: 3, L3: 0 | Giải thích được Q = 7 |
| Cơ chế | Bậc cao nhất, một lần | Không lặp, không cộng dồn |
| Bậc được áp dụng | 6 | Ngưỡng cao nhất đã đạt |
| Quyền theo SKU quà | S: 2; C: 1 | Lượng khách có quyền nhận |
| Trạng thái cam kết | Chưa giữ / đã giữ / đã giao | Không lẫn dự kiến với đảm bảo |
| Nguồn liên kết dòng quà | Quyền quà của GIFT-P1 | Phục vụ điều chỉnh và truy vết |

Không nhất thiết mọi thông tin đều xuất hiện trên màn hình khách. Tuy vậy, hệ thống phải lưu hoặc tái dựng được căn cứ để giải thích tại sao khách có hai S thay vì bốn S.

### 6.2. Khi khách được chọn quà

Một chính sách “chọn tối đa hai quà trong danh sách” khác với “nhận hai S”. Phải xác định danh sách, lượng được chọn, giới hạn từng SKU và quyền chọn lại khi tồn kho thay đổi.

Ví dụ quyền hai suất, mỗi suất chọn một trong S hoặc T:

```text
số S được chọn + số T được chọn <= 2
số S được chọn, số T được chọn là số nguyên không âm
```

Nếu bắt buộc chọn đủ trước khi đặt hàng, ràng buộc là tổng bằng 2. Nếu cho phép từ chối quà, tổng có thể nhỏ hơn 2; quyền gốc vẫn là hai suất nhưng số yêu cầu giao ít hơn. Không tự thêm hàng khách đã từ chối khi xử lý lại yêu cầu đặt hàng.

Việc lựa chọn không tự bảo đảm tồn kho. Để cam kết hai suất gồm một S và một T, phải giữ đúng một S và một T. Nếu T hết, đưa ra lựa chọn có thật để khách xác nhận; không âm thầm thay bằng S.

### 6.3. Bảng bậc không phải lúc nào cũng tăng theo từng SKU

Có chương trình bậc 3 tặng S nhưng bậc 6 chuyển sang chỉ tặng C. Tổng “giá trị quà” có thể tăng theo cách doanh nghiệp định nghĩa, trong khi số S giảm về 0. Nếu chọn chính sách đó, phải thông báo rõ việc **thay thế** quà bậc thấp và điều chỉnh dòng quà tương ứng.

Không viết kiểm tra chung “Q tăng thì mọi SKU quà đều không giảm” cho mọi chương trình. Kiểm tra đó chỉ đúng với bảng tổng quyền được thiết kế tăng hoặc giữ nguyên từng thành phần, như P1 trong bài này.

## 7. Từ giỏ dự kiến đến đơn có quyền nhận quà

### 7.1. Các mốc nghiệp vụ

| Mốc | Cách xử lý quyền quà |
|---|---|
| Xem giỏ | Tính quyền dự kiến trên dữ liệu giỏ hiện tại, nêu điều kiện còn phụ thuộc tồn kho nếu chưa giữ |
| Sửa giỏ | Vô hiệu kết quả cũ, tính lại Q, bậc, dòng quà và tổng phải trả |
| Xác nhận đặt hàng | Kiểm tra lại điều kiện, phiên bản, hạn mức và giữ chỗ hàng mua lẫn quà |
| Chờ thanh toán | Duy trì hoặc giải phóng chỗ giữ theo thời hạn đã chốt; không coi mọi giỏ là đã dùng quyền |
| Thanh toán thành công | Ghi nhận trạng thái theo luồng đơn; không tạo thêm quyền quà lần hai |
| Chuẩn bị và giao | Dùng lượng quà đã cam kết, theo dõi giao từng phần nếu có |
| Hủy hoặc trả một phần | Tính lại quyền theo chính sách đơn, đối chiếu quà chưa giao và đã giao |
| Hủy toàn bộ | Quyền còn lại về 0; giải phóng chỗ chưa dùng, xử lý phần đã giao nếu có |

Cửa hàng cần chọn rõ thời điểm chốt phiên bản chính sách. P1 giả định quyền được cam kết ở lúc xác nhận đơn và giữ chỗ thành công. Nếu chương trình thay bảng sau đó, không tự thay quyền của đơn đã cam kết bằng bảng mới.

### 7.2. Giữ bản chính sách của đơn để tính lại nhất quán

Khi một đơn theo P1 bị trả một phần sau khi chương trình kết thúc, cần tính quyền mới theo P1 và lượng hàng còn giữ, không vì chương trình đã hết thời gian mà biến mọi quyền còn lại thành 0.

Ngược lại, trước lúc xác nhận, kết quả giỏ chỉ là dự kiến. Nếu chính sách hoặc tồn kho thay đổi, phải báo kết quả mới trước khi hoàn tất đặt hàng theo quy tắc đã chốt. Không thu tiền theo phiên bản giỏ mới nhưng cấp quà theo phiên bản cũ mà không có quyết định nghiệp vụ.

Nếu hỗ trợ tăng số lượng hoặc thêm hàng sau khi đặt, phải chọn một trong các hướng rõ ràng: điều chỉnh đơn theo chính sách được phép, tạo đơn mới, hoặc không hỗ trợ. Không mặc định các dòng thêm sau luôn hưởng ưu đãi đã hết hạn.

### 7.3. Thời hạn giữ chỗ và sự kiện đến muộn

Ví dụ một đơn chờ thanh toán có thời hạn giữ quà 15 phút. Nếu hết hạn, chỗ giữ phải được giải phóng theo chính sách, nhưng không được xóa lịch sử quyền đã tính. Khi thông báo thanh toán thành công đến sau thời hạn, hệ thống cần kiểm tra lại khả năng thực hiện trước khi hứa giao quà.

Cách xử lý có thể là tái giữ chỗ thành công rồi tiếp tục, hoặc chuyển vào luồng ngoại lệ đã công bố. Không dùng thông báo thanh toán đến muộn làm lý do tự tặng lại ngoài tồn, cũng không tự mất quà sau khi đã nhận tiền mà không có xử lý rõ ràng cho khách.

## 8. Hủy và trả một phần: tính quà theo hàng khách thực sự giữ

### 8.1. Công thức đối chiếu theo từng SKU

Khi đơn thay đổi, cần hai bước tách biệt:

1. Tính `E_mới` từ số lượng hàng mua còn giữ theo chính sách của đơn.
2. Đối chiếu với quà đã giao, quà đã thu hồi và quà còn giữ chỗ để quyết định phần được giao tiếp hoặc cần thu hồi.

Với từng SKU quà `g`:

```text
D_g = số đã giao_g - số quà đã thu hồi được chấp nhận_g

Lượng có thể giao thêm_g = max(E_mới_g - D_g, 0)
Lượng đã giao vượt quyền_g = max(D_g - E_mới_g, 0)
```

Lượng giữ chỗ chưa giao cần được điều chỉnh về nhu cầu còn phải giao, có xét số đã xuất kho nhưng chưa giao theo luồng vận hành thực tế. Không dùng công thức quyền để tự nhập kho quà đang trên đường hoặc quà khách chưa trả.

### 8.2. Trả hai A trong đơn mẫu

Đơn ban đầu đã giao đủ hàng mua và quà:

```text
Hàng mua ban đầu: A = 4, B = 3, X = 2
Q ban đầu = 7
Quà đã giao: 2 S + 1 C
```

Khách trả 2 A và yêu cầu được chấp nhận. Giả sử chưa có lần trả nào trước đó:

```text
Hàng giữ lại: A = 2, B = 3, X = 2
Q mới = 2 + 3 = 5
E_mới = 1 S + 0 C
Quà vượt quyền = 1 S + 1 C
Tiền hàng A được xét hoàn = 2 × 100.000 = 200.000 đồng
```

Theo P1, khách vẫn có quyền giữ **một S**. Không thu hồi cả hai S chỉ vì đơn không còn ở bậc 6. Nếu khách trả kèm một S và một C theo điều kiện tiếp nhận, quyền và lượng giữ thực tế sẽ khớp.

Tiền hoàn 200.000 đồng ở trên chỉ là phần hàng mua trong giả định không có giảm giá; phí giao 40.000 đồng không hoàn trong ca này theo chính sách giả định. Khi hai quà vượt quyền đã được tiếp nhận hợp lệ, số tiền được duyệt hoàn cho hai A là 200.000 đồng.

Nếu khách chưa trả quà vượt quyền, P1 đưa hồ sơ vào trạng thái cần xử lý quà trước khi chốt khoản hoàn liên quan. **Không tự trừ giá bán lẻ của quà** khỏi 200.000 đồng. Nếu doanh nghiệp muốn có phương án giữ quà và khấu trừ, phải xác định trước cơ sở số tiền, điều kiện áp dụng, cách thông báo và chấp thuận; đó là chính sách khác cần phân tích riêng.

### 8.3. So sánh các tình huống độc lập

Các ca sau đều xuất phát từ đơn mẫu ban đầu, không nối tiếp ca trả hai A:

| Tình huống | Q còn lại | Quyền còn lại | Hệ quả về quà |
|---|---:|---|---|
| Trả một X | 7 | 2 S, 1 C | Không đổi quyền vì X không đóng góp Q |
| Trả một B | 6 | 2 S, 1 C | Vẫn ở đúng bậc 6, không thu hồi quà |
| Trả ba B | 4 | 1 S, 0 C | Thu hồi phần vượt quyền: 1 S, 1 C nếu đã giao đủ |
| Trả toàn bộ A và B, giữ X | 0 | 0 S, 0 C | Không còn quyền quà của P1 |
| Hủy hai A trước khi quà xuất kho | 5 | 1 S, 0 C | Giảm chỗ giữ đi 1 S và 1 C, không tạo yêu cầu khách trả quà chưa nhận |

Nếu doanh nghiệp hủy một phần do thiếu hàng, cần chính sách riêng về quyền lợi khách: giữ quyền quà ban đầu hay tính lại như khách tự trả? Không tự coi hai nguyên nhân là giống nhau. Ví dụ trong bài dùng quy tắc tính lại khi khách chủ động hủy hoặc trả; cách bồi hoàn khi lỗi thuộc cửa hàng phải được chốt riêng.

### 8.4. Không dùng giá tham chiếu của quà làm tiền hoàn

Nếu dòng S có “giá tham chiếu 20.000 đồng” nhưng giá phải trả bằng 0, khách không mặc nhiên được hoàn 20.000 đồng khi trả S. Tương tự, mất quyền một S không tự tạo khoản phải thu 20.000 đồng.

Nếu chương trình thực tế phân bổ một phần giá của gói bán vào từng thành phần, cần dùng đúng số tiền đã phân bổ và chính sách hoàn của gói đó. Không đồng thời coi cùng một S là quà miễn phí để quảng bá, rồi dùng toàn bộ giá niêm yết làm khoản khấu trừ ngoài quy tắc khi khách trả hàng.

### 8.5. Nhiều lần trả không được hoàn hoặc thu hồi lặp

Giả sử sau khi trả hai A ở mục 8.2, hồ sơ đã chốt và khách giữ lại một S. Khi có yêu cầu trả tiếp, đầu vào phải là số lượng còn lại và lịch sử đã xử lý. Không lấy lại số lượng ban đầu rồi cộng thêm một yêu cầu thu hồi cốc đã thu hồi.

Yêu cầu gửi lại cùng mã trả hàng phải trả lại kết quả cũ hoặc trạng thái hiện tại của chính hồ sơ đó. Chỉ yêu cầu mới hợp lệ mới được làm giảm số lượng còn giữ. Điều này bảo vệ cả tiền hoàn lẫn số quà cần thu hồi.

## 9. Tồn kho cuối cùng, xử lý đồng thời và gửi lại yêu cầu

### 9.1. Tách quyền tính được khỏi lượng có thể cam kết

P1 cho giỏ `Q = 7` quyền `2 S + 1 C` dù kho tại một thời điểm chỉ còn `1 S + 1 C`. Thiếu một S không làm kết quả toán học thành `1 S + 1 C`. Đó là tình huống không đủ khả năng thực hiện toàn bộ quyền theo chính sách.

P1 yêu cầu giữ đủ trước khi xác nhận. Khi thiếu, hệ thống phải trả về tình huống hết quà và yêu cầu khách quyết định theo các lựa chọn mà cửa hàng cho phép, chẳng hạn sửa giỏ hoặc tiếp tục không nhận quà nếu có chính sách và khách đồng ý. Không âm thầm hạ từ bậc 6 xuống bậc 3 chỉ vì kho còn ít.

Nếu một chương trình chỉ bảo đảm quà “đến khi hết” ở thời điểm đặt hàng, thời điểm kiểm tra và thông báo phải rõ. Ghi chú chung trên trang giới thiệu không thay thế phản hồi về giỏ cụ thể ngay lúc xác nhận.

### 9.2. Hai khách tranh suất quà cuối

Giả sử kho còn đúng một C khả dụng; hai giỏ riêng đều có `Q = 7` và đều cần một C. Cả hai có thể đã xem giỏ khi màn hình còn báo có quà.

Khi xác nhận, thao tác chiếm tồn phải bảo đảm chỉ một yêu cầu được giữ C cuối cùng. Kết quả chấp nhận:

- Một đơn giữ đủ hàng và quà, được cam kết theo P1.
- Đơn còn lại không bị báo đặt thành công với lời hứa giao C chưa có chỗ giữ. Đơn nhận phản hồi cần cập nhật quà hoặc xử lý ngoại lệ theo chính sách.
- Không tồn tại hai chỗ giữ hợp lệ cùng tiêu thụ một C khả dụng.
- Nếu bước sau thất bại, chỗ giữ đã chiếm nhưng không còn sử dụng được giải phóng hoặc được đối soát; không bị treo vô hạn.

Cần tính cả trường hợp sản phẩm mua cuối cùng bị tranh, không chỉ quà cuối cùng. Nếu không giữ được A khiến lượng mua thực tế giảm, quyền theo A cũng phải được xử lý cùng giao dịch nghiệp vụ. Không để khách có một đơn đã xác nhận với hàng mua ít hơn nhưng quà vẫn mang quyền của số lượng cũ, trừ khi có chính sách chủ động giữ quyền đó.

### 9.3. Một ý định đặt hàng không sinh nhiều bộ quà

Khách nhấn đặt hai lần, mạng bị mất phản hồi hoặc cổng thanh toán gửi thông báo lặp không phải là hai lần đạt chương trình.

Một yêu cầu đặt hàng cần có mã nhận diện ý định và kết quả gắn với phiên bản giỏ. Khi nhận lại cùng mã và cùng nội dung:

- Trả về đơn hoặc trạng thái của lần xử lý trước.
- Không tạo thêm đơn, thêm quyền, thêm chỗ giữ quà hay thêm lượt tiêu hao hạn mức.
- Không tự giải phóng chỗ giữ của một đơn đã thành công chỉ vì yêu cầu thứ hai bị coi là trùng.

Nếu cùng mã nhưng nội dung khác, chẳng hạn Q từ 7 thành 10, phải từ chối xung đột hoặc yêu cầu một ý định mới theo quy tắc đã chọn. Không dùng mã cũ để lấy quà bậc 10 trong khi số tiền và đơn cũ vẫn ở Q bằng 7.

### 9.4. Sự kiện giao và trả cũng có thể đến lặp hoặc sai thứ tự

Một thông báo “đã giao C” lặp không được tăng số C đã giao từ 1 lên 2. Một thông báo tiếp nhận quà trả đến trước cập nhật nhận hàng mua cần được gắn cùng hồ sơ thay vì tạo hoàn tiền ngay không có căn cứ.

Nên đối soát theo mã đơn, dòng, quyền quà, chỗ giữ và hồ sơ trả để phát hiện:

- Đã cam kết nhưng thiếu chỗ giữ hợp lệ.
- Đã giao vượt lượng được cam kết mà không có điều chỉnh được duyệt.
- Đã hủy nhưng vẫn còn giữ quà không phục vụ giao hàng.
- Đã thu hồi quà nhưng vẫn yêu cầu khách trả lại lần nữa.

Đối soát sửa sự lệch trạng thái, không phải cơ hội tự đổi chính sách quyền quà đã chốt với khách.

## 10. Sơ đồ quyết định từ thay đổi giỏ đến điều chỉnh quyền

```mermaid
flowchart TD
    A["Giỏ thay đổi hoặc khách xác nhận"] --> B["Đọc đúng phiên bản giỏ và chính sách"]
    B --> C["Lọc dòng hợp lệ và tính Q"]
    C --> D["Áp dụng cơ chế bậc và hạn mức"]
    D --> E["Lập quyền quà theo từng SKU"]
    E --> F{"Chỉ xem giỏ?"}
    F -->|Có| G["Hiển thị quyền dự kiến và tổng phải trả"]
    F -->|Không| H{"Ý định đặt đã xử lý?"}
    H -->|Có cùng nội dung| I["Trả lại đơn hoặc trạng thái cũ"]
    H -->|Mã cũ khác nội dung| X["Từ chối xung đột không tạo mới"]
    H -->|Chưa| J["Kiểm tra và giữ hàng mua cùng quà"]
    J --> K{"Giữ đủ theo chính sách?"}
    K -->|Không| L["Không hứa thiếu quà và thông báo lựa chọn"]
    K -->|Có| M["Chốt đơn và lưu căn cứ quyền"]
    M --> N["Theo dõi thanh toán và giao từng dòng"]
    N --> O{"Có hủy hoặc trả hợp lệ?"}
    O -->|Có| P["Tính lại quyền theo hàng còn giữ"]
    P --> Q["Giảm chỗ giữ hoặc xử lý quà vượt quyền"]
    Q --> R["Chốt điều chỉnh và khoản hoàn được duyệt"]
```

Sơ đồ diễn tả các quyết định nghiệp vụ, không yêu cầu mọi thao tác phải nằm trong một giao dịch cơ sở dữ liệu. Dù triển khai qua nhiều hệ thống, trạng thái trung gian, điều kiện xác nhận và cách bù trừ phải giữ được cam kết: không cấp lặp, không hứa vượt tồn và không thu hồi sai quyền còn lại.

Nhánh thanh toán thất bại hoặc hết hạn phải gắn với quy tắc giải phóng chỗ giữ ở mục 7. Không mặc định một thông báo thanh toán thành công tự động đi thẳng đến giao hàng khi chỗ giữ đã hết hiệu lực.

## 11. Tiêu chí nghiệm thu trọng tâm

Các ca dưới đây dùng chính sách P1, trừ hàng nào nêu cơ chế khác. Khi kiểm thử số quà, cần quan sát cả kết quả quyền theo SKU, dòng quà và chỗ giữ liên quan, không chỉ một thông báo “áp dụng thành công”.

| Mã | Dữ kiện hoặc hành động | Kết quả cần kiểm chứng |
|---|---|---|
| Q01 | Q lần lượt là 0 và 2 | Không có quyền S hoặc C; không sinh dòng quà hay chỗ giữ quà |
| Q02 | Q = 3 | Đúng 1 S, 0 C; ngưỡng bao gồm giá trị bằng 3 |
| Q03 | Q = 5 | Vẫn 1 S, 0 C; không làm tròn lên bậc 6 |
| Q04 | Q = 6 | Đúng 2 S, 1 C, không cộng thêm 1 S của bậc 3 |
| Q05 | Q = 10 rồi tăng lên 17 | Cả hai đều 4 S, 1 C vì P1 chỉ một lần ở bậc cao nhất |
| Q06 | Dùng chính sách lặp theo khối 10 với Q = 17 | Đúng 6 S, 2 C; không dùng kết quả của P1 |
| Q07 | Dùng chính sách cứ mỗi 3 nhận 1 S, Q = 8 | Đúng 2 S; phần dư 2 không tạo thêm quà |
| Q08 | Hai dòng A tổng 4 và một dòng B có 3 | Q = 7; gộp hoặc tách dòng không làm đổi quyền 2 S, 1 C |
| Q09 | Thêm nhiều X vào giỏ Q = 7 | Q không đổi; X không giúp tăng bậc |
| Q10 | Sinh 2 S và 1 C vào giỏ Q = 7 | Q vẫn bằng 7; không lấy chính quà đẩy lên bậc 10 |
| Q11 | Bớt hai A từ giỏ mẫu trước khi xác nhận | Q = 5, chỉ còn 1 S; C và phần S dư được gỡ khỏi yêu cầu giao |
| Q12 | Tổng số lượng hiển thị đủ nhưng không đủ thành phần theo chính sách 2 A + 1 B | Không dùng tổng đơn giản thay cho kiểm tra từng nhóm điều kiện |
| Q13 | Hai khách cùng cần C cuối cùng | Tối đa một đơn chiếm được C; đơn còn lại không bị cam kết quà không có tồn |
| Q14 | Không giữ được sản phẩm mua cuối cùng | Không giữ nguyên cam kết theo Q cũ như thể hàng mua vẫn đủ; không để chỗ giữ mồ côi |
| Q15 | Gửi lại cùng ý định đặt với cùng nội dung | Một đơn, một quyền, một tập chỗ giữ có hiệu lực; phản hồi nhất quán |
| Q16 | Gửi cùng mã ý định nhưng thay Q từ 7 thành 10 | Phát hiện xung đột; không nâng quà hoặc thu tiền theo hai nội dung khác nhau |
| Q17 | Giỏ đổi từ phiên bản 12 sang 13 trong lúc xác nhận | Không xác nhận giá của phiên bản này với quyền quà của phiên bản kia |
| Q18 | Sau giao đầy đủ, trả một B của đơn mẫu | Q còn 6; vẫn giữ 2 S, 1 C; không tạo thu hồi quà |
| Q19 | Sau giao đầy đủ, trả hai A của đơn mẫu | Q còn 5; quyền còn 1 S; ghi nhận vượt quyền 1 S và 1 C, không thu hồi cả hai S |
| Q20 | Yêu cầu trả hai A được gửi lại cùng mã | Không giảm Q hoặc tính tiền hoàn thêm lần nữa; không thu hồi lặp quà |
| Q21 | P1 đã chốt đơn, bảng bậc đang chạy được đổi sang P2 | Tính lại khi trả theo bản chính sách của đơn; không xóa quyền chỉ vì P1 đã kết thúc |
| Q22 | Hết hạn giữ, sau đó mới nhận thông báo thanh toán thành công | Kiểm tra lại khả năng thực hiện hoặc vào ngoại lệ; không tự giao quà vượt tồn |
| Q23 | Chính sách chọn tối đa hai suất; khách chọn một và từ chối suất còn lại | Không tự thêm suất thứ hai; kết quả gửi lại vẫn giữ lựa chọn đã xác nhận |
| Q24 | Quà đã giao một phần, sau đó đơn hạ bậc | Đối chiếu theo từng SKU giữa quyền mới, đã giao và chưa giao; chỉ giữ hoặc thu hồi lượng thực sự cần |

Với ca liên quan tiền, cần kiểm tra cả tổng khách phải trả lúc đặt và số tiền được duyệt hoàn. Chẳng hạn đơn mẫu phải trả 1.050.000 đồng; khi trả hai A và hoàn thành xử lý quà theo P1, phần hoàn tiền hàng là 200.000 đồng, không cộng giá tham chiếu của quà.

## Lỗi thường gặp và cách sửa

| Sai lầm | Hậu quả cụ thể | Cách làm rõ hoặc sửa |
|---|---|---|
| Chỉ ghi “mua nhiều tặng nhiều” | Nhóm phát triển tự chọn cơ chế lặp hoặc một lần | Ghi tên cơ chế cùng các kết quả tại Q sát ngưỡng và vượt ngưỡng cao nhất |
| Cộng tất cả bậc trong bảng tổng quyền | Q = 10 nhận 7 S, 2 C thay vì 4 S, 1 C | Đánh dấu rõ bảng tổng quyền; nếu cần cộng dồn, dùng bảng phần tăng thêm |
| Đếm theo số dòng | Tách A thành hai dòng làm tăng quyền | Đếm số lượng theo đơn vị và phạm vi cộng gộp đã chốt |
| Tính quà vào Q | Quà tự tạo quyền mới, thậm chí lặp vô hạn | Lọc theo vai trò hàng mua trước khi cộng số lượng |
| Đếm tên “hộp 6” thành sáu đơn vị | Giỏ đạt bậc dù không mua đủ đơn vị chính sách | Dùng đơn vị xét điều kiện và quy đổi có cấu hình |
| Dùng tồn kho làm phép cắt quyền | Khách không biết mình bị mất một phần quà đã đạt | Tách quyền tính được khỏi trạng thái giữ đủ hoặc thiếu tồn |
| Gộp các loại quà thành một con số | Giao sai loại hoặc đổi ngang không có căn cứ | Lưu số lượng theo SKU hoặc theo suất lựa chọn có ràng buộc |
| Bỏ qua phiên bản giỏ và chính sách | Giá và quà thuộc hai lần tính khác nhau | Chốt căn cứ tính, phát hiện kết quả cũ trước xác nhận |
| Chỉ kiểm tra trùng ở giao diện | Gửi lại qua mạng vẫn tạo nhiều quyền | Nhận diện ý định đặt và xử lý lặp ở nơi cam kết quyền, tồn và đơn |
| Trả một phần thì xóa toàn bộ quà | Khách mất cả phần vẫn được hưởng ở bậc thấp | Tính E_mới rồi đối chiếu từng SKU, không dùng cờ có hoặc không có quà |
| Mọi lần trả đều dùng số lượng ban đầu | Hoàn hoặc thu hồi nhiều lần cho cùng hàng | Dùng số lượng còn giữ và lịch sử hồ sơ đã xử lý |
| Tự trừ giá niêm yết của quà | Khoản hoàn không khớp số tiền khách thực trả và chính sách | Tách tiền hàng, tiền được hoàn và nghĩa vụ trả quà; không suy giá khấu trừ |
| Nhập kho ngay khi tạo yêu cầu trả | Kho có lượng quà chưa thực nhận để bán tiếp | Chỉ tăng tồn theo mốc tiếp nhận và điều kiện hàng đạt yêu cầu |
| Cho rằng Q tăng thì mọi quà đều tăng | Bác nhầm chính sách thay thế quà ở bậc cao | Kiểm tra tính đơn điệu theo thiết kế bảng, không áp đặt cho mọi chương trình |

## Bài thực hành

Mỗi bài là một tình huống độc lập. Các mức giá và số lượng chỉ là dữ liệu giả định để luyện tính; không cộng dồn dữ kiện giữa các bài.

### Bài 1. Nhận diện cơ chế trước khi tính

Một giỏ có 17 đơn vị hàng mua hợp lệ. Bảng bậc ghi:

| Ngưỡng | S | C |
|---:|---:|---:|
| 3 | 1 | 0 |
| 6 | 2 | 1 |
| 10 | 4 | 1 |

Hãy tính quyền quà cho bốn chính sách riêng:

1. Bảng là tổng quyền, chỉ nhận bậc cao nhất một lần.
2. Cứ mỗi 3 đơn vị hàng mua nhận một S; bỏ qua bảng bậc.
3. Mỗi khối 10 nhận bậc 10, phần dư xét bậc cao nhất trong bảng tổng quyền.
4. Bảng là phần quà tăng thêm tại từng mốc, mỗi mốc chỉ nhận một lần.

Sau đó viết một câu chỉ ra vì sao không thể chỉ gửi bảng trên cho nhóm triển khai mà không mô tả cơ chế.

<details>
<summary>Tự đối chiếu bài 1</summary>

1. Bậc cao nhất là 10: `4 S + 1 C`.
2. `floor(17/3) = 5`: `5 S`, dư 2 đơn vị không tạo thêm suất.
3. Một khối 10 và dư 7: `(4 S + 1 C) + (2 S + 1 C) = 6 S + 2 C`.
4. Vượt cả ba mốc: `(1+2+4) S + (0+1+1) C = 7 S + 2 C`.

Cùng dữ liệu ngưỡng có thể cho bốn kết quả khác nhau vì chưa xác định bảng là tổng quyền hay phần tăng thêm và có cho phép lặp hay không. Phải chốt nghĩa của bảng trước khi kiểm tra phép tính.

</details>

### Bài 2. Giỏ nhiều dòng và hoàn một phần

Áp dụng P1 với bảng tổng quyền cao nhất một lần. Đơn không có giảm giá, các mức giá là số tiền phải trả trên dòng; phí vận chuyển không hoàn trong bài này.

| Dòng | Vai trò | Số lượng | Đơn giá |
|---|---|---:|---:|
| A1 | Hàng mua hợp lệ A | 2 | 100.000 |
| A2 | Hàng mua hợp lệ A | 3 | 100.000 |
| B1 | Hàng mua hợp lệ B | 2 | 150.000 |
| X1 | Hàng mua ngoài chương trình | 1 | 80.000 |

Phí vận chuyển 40.000 đồng. Toàn bộ hàng và quà được giao đủ. Sau đó khách trả cả 3 A thuộc A2; yêu cầu trả được chấp nhận. Chính sách yêu cầu trả lại quà đã giao vượt quyền mới, không tự khấu trừ giá quà.

Hãy xác định:

1. Q, bậc và quyền quà lúc đặt.
2. Tổng phải trả lúc đặt.
3. Q và quyền quà sau khi trả 3 A.
4. Quà vượt quyền phải xử lý và tiền hàng được duyệt hoàn khi nghĩa vụ trả quà hoàn tất.
5. Nếu khách gửi lại cùng yêu cầu trả, số lượng hàng giữ và tiền hoàn có thay đổi thêm không?

<details>
<summary>Tự đối chiếu bài 2</summary>

1. Q ban đầu bằng `2 + 3 + 2 = 7`; X không được tính. Bậc 6 cho `2 S + 1 C`.
2. Tiền hàng bằng `2×100.000 + 3×100.000 + 2×150.000 + 1×80.000 = 880.000 đồng`. Cộng phí 40.000 thành **920.000 đồng**. Quà không làm tăng tiền mua.
3. Sau trả A2, Q còn `2 + 2 = 4`, thuộc bậc 3, quyền còn `1 S + 0 C`.
4. Vì đã giao `2 S + 1 C`, phần vượt quyền là `1 S + 1 C`. Khi đã tiếp nhận quà theo điều kiện chính sách, tiền hàng được duyệt hoàn là `3×100.000 = 300.000 đồng`; không cộng hoặc trừ giá tham chiếu quà. Phí vận chuyển không hoàn theo giả định của bài.
5. Cùng mã yêu cầu trả không được giảm tiếp ba A hoặc tạo thêm khoản hoàn 300.000 đồng. Kết quả hiện tại của cùng hồ sơ được trả lại.

Việc A nằm trên hai dòng không làm thay đổi phép cộng Q. Khi trả, vẫn cần biết đúng dòng và số lượng đã xử lý để không trả vượt lượng còn lại.

</details>

### Bài 3. Quà cuối cùng và đơn gửi lại

Hai giỏ K1 và K2 đều có Q bằng 7 theo P1; mỗi giỏ dự kiến nhận `2 S + 1 C`. Kho khả dụng còn `4 S + 1 C`. Hàng mua của cả hai giỏ đều đủ tồn. K1 và K2 xác nhận gần như đồng thời. K1 dùng mã ý định I1. Hệ thống đã giữ đủ quà và xác nhận đơn K1, nhưng khách K1 không nhận được phản hồi nên gửi lại I1 với đúng nội dung cũ. K2 chưa được xác nhận.

Trả lời:

1. Có thể xác nhận cả hai đơn cùng cam kết đủ quà không?
2. Sau thành công của K1, quà khả dụng còn bao nhiêu nếu chưa có sự kiện giải phóng hoặc nhập thêm?
3. I1 gửi lại phải tạo kết quả gì đối với đơn, quyền và chỗ giữ?
4. Có được tự giảm quà K2 xuống chỉ còn S để vẫn báo đơn thành công không?
5. Nếu K1 hủy hợp lệ trước khi xuất quà và chỗ giữ đã được giải phóng, K2 có tự động có đơn được xác nhận không?

<details>
<summary>Tự đối chiếu bài 3</summary>

1. Không. Chỉ có một C khả dụng nên tối đa một đơn có thể cam kết đủ bộ quà ở thời điểm này.
2. K1 chiếm `2 S + 1 C`, còn `2 S + 0 C` khả dụng. Đây là lượng sau giữ chỗ, không phải khẳng định đã xuất kho.
3. Trả đơn hoặc trạng thái đã có của I1, không tạo thêm đơn, quyền hoặc chỗ giữ. Phản hồi bị mất không làm K1 đạt ưu đãi lần thứ hai.
4. Không theo P1. K2 vẫn tính được quyền `2 S + 1 C` nhưng chưa đủ khả năng cam kết. Phải thông báo thiếu quà và chỉ thực hiện phương án khác nếu chính sách cho phép và khách đã lựa chọn, không âm thầm hạ quyền.
5. Không tự động. Tồn khả dụng có thể trở lại `4 S + 1 C` nếu không có hoạt động khác, nhưng K2 vẫn cần một bước xác nhận hợp lệ trên dữ liệu hiện tại. Nếu cửa hàng có cơ chế chờ tự động đã được khách chấp nhận, cơ chế đó cũng phải kiểm tra lại điều kiện và tồn trước khi cam kết.

Điểm cần bảo toàn là một C chỉ phục vụ một cam kết có hiệu lực tại một thời điểm. Việc giải phóng chỗ giữ không tự biến một giỏ thất bại trước đó thành đơn thành công.

</details>

### Bài 4. Thiết kế đối chiếu khi điều kiện theo thành phần và giao quà từng phần

Đây là chính sách độc lập **P4**, không dùng bảng P1: cứ mỗi bộ hàng mua `2 A + 1 B` nhận `2 S + 1 C`, được lặp nhưng tối đa hai lượt trên một đơn. Mỗi đơn vị A hoặc B chỉ được dùng trong một bộ điều kiện; A và B là hai SKU khác nhau. Quà không đóng góp điều kiện. Khi khách trả hàng, tính lại theo số lượng còn giữ và P4; phải xử lý quà đã giao vượt quyền trước khi duyệt khoản hoàn liên quan, không khấu trừ giá tham chiếu.

Đơn ban đầu gồm `5 A × 100.000đ` và `3 B × 200.000đ`, không giảm giá; phí giao 30.000đ, không hoàn. Đã thanh toán toàn bộ, đã giao đủ hàng mua. Quà đã giao `2 S + 1 C`; phần còn phải giao vẫn giữ chỗ, chưa xuất kho. Sau đó diễn ra **nối tiếp**:

- R41 trả hai A, được tiếp nhận hợp lệ và xử lý xong.
- R42 trả tiếp hai A khác từ lượng còn giữ. Chưa nhận lại quà tại lúc tiếp nhận hàng mua; sau đó khách trả đủ quà vượt quyền và được tiếp nhận hợp lệ.
- R42 được gửi lại với đúng mã và cùng nội dung khi khoản hoàn của R42 đã được duyệt.

Yêu cầu:

1. Viết công thức số lượt có xét giới hạn; tính số lượt, quyền quà và tổng phải trả ban đầu.
2. Lập một bảng đối chiếu cho bốn mốc: ban đầu; sau R41; R42 đã nhận hàng mua nhưng chưa nhận quà; R42 đã nhận đủ quà. Mỗi mốc ghi A, B còn giữ, số lượt, quyền S/C, quà đã giao còn ở khách, quà giữ chỗ và phần cần thu hồi. Nêu tiền hàng được xét hoàn cho từng hồ sơ và khi nào được duyệt.
3. Viết hai tiêu chí Given–When–Then riêng: R42 gửi lại không hoàn lặp; giảm quyền không biến quà chưa nhận lại thành tồn khả dụng.
4. Nêu tối thiểu sáu dữ kiện phải lưu để hai lần trả dùng đúng căn cứ, không bắt đầu lại từ đơn ban đầu.

<details>
<summary>Tự đối chiếu bài 4</summary>

1. `L = min(floor(q_A / 2), floor(q_B / 1), 2)`; quyền là `(2L S, L C)`. Ban đầu `L = min(2, 3, 2) = 2`, nhận `4 S + 2 C`. Tiền hàng `500.000 + 600.000 = 1.100.000đ`; cộng phí thành **1.130.000đ**. Không lấy tổng tám sản phẩm chia ba vì điều kiện bắt buộc đúng thành phần.
2. Bảng đối chiếu dưới đây giữ riêng lịch sử giao và lượng thu hồi:

| Mốc | A, B còn giữ | Lượt L | Quyền quà | Quà đã giao còn ở khách | Giữ chỗ quà chưa giao | Phần cần thu hồi |
|---|---|---:|---|---|---|---|
| Ban đầu theo trạng thái đã cho | A:5, B:3 | 2 | 4 S, 2 C | 2 S, 1 C | 2 S, 1 C | 0 S, 0 C |
| Sau R41 xử lý xong | A:3, B:3 | 1 | 2 S, 1 C | 2 S, 1 C | 0 S, 0 C | 0 S, 0 C |
| R42 đã nhận hai A, chưa nhận lại quà | A:1, B:3 | 0 | 0 S, 0 C | 2 S, 1 C | 0 S, 0 C | 2 S, 1 C |
| R42 đã nhận đủ quà hợp lệ | A:1, B:3 | 0 | 0 S, 0 C | 0 S, 0 C | 0 S, 0 C | 0 S, 0 C |

Ở R41, quyền giảm `2 S + 1 C` nhưng lượng đã giao bằng đúng quyền mới, nên **chỉ giải phóng phần giữ chỗ 2 S, 1 C**, không thu hồi quà của khách. Phần tiền hàng xét hoàn là `2 × 100.000 = 200.000đ`; có thể duyệt khi R41 hoàn tất điều kiện vì không có quà vượt quyền đã giao. Ở R42, L về 0; phần tiền hàng xét hoàn cũng là 200.000đ nhưng còn chờ nhận lại `2 S + 1 C` theo P4. Sau khi tiếp nhận hợp lệ, duyệt một lần 200.000đ cho R42. Tổng hai kết quả duyệt hoàn là 400.000đ, không bao gồm phí 30.000đ hoặc giá tham chiếu quà; không coi trạng thái duyệt là bằng chứng tiền đã chuyển thành công.

3. Hai tiêu chí có thể viết:
   - **Given** R42 đã được duyệt hoàn 200.000đ và số lượng còn giữ là A:1, B:3; **When** cùng R42, cùng nội dung đến lại; **Then** trả kết quả hồ sơ hiện tại, không giảm thêm A, không thu hồi quà lần nữa và không tạo thêm khoản hoàn 200.000đ.
   - **Given** R42 đã chấp nhận hai A nhưng `2 S + 1 C` vẫn ở khách; **When** hệ thống tính quyền mới bằng 0; **Then** ghi nhận quà vượt quyền chờ tiếp nhận, chưa tăng tồn khả dụng từ số quà đó. Việc nhập tồn còn phải qua mốc tiếp nhận và kiểm tra điều kiện hàng theo vận hành, không chỉ căn cứ khách đã gửi yêu cầu trả.
4. Dữ kiện tối thiểu gồm: mã đơn và dòng mua; số lượng gốc/còn giữ/đã trả hợp lệ từng dòng; phiên bản P4 và cơ chế bộ `2 A + 1 B`; hạn mức hai lượt; quyền quà mới theo SKU; lượng quà giữ chỗ, đã giao, đã tiếp nhận; mã R41/R42 cùng nội dung và trạng thái; phần tiền thực trả được phân cho lượng hàng trả và lịch sử duyệt/chuyển hoàn. Lưu căn cứ sau R41 giúp R42 bắt đầu từ A:3, B:3, không từ A:5, B:3.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao cụm “từ 3 sản phẩm” không đủ kết luận quà được lặp khi Q bằng 7?
2. Cùng bảng bậc, điều gì thay đổi nếu con số ở mỗi dòng là tổng quyền thay vì quà tăng thêm?
3. Quyền tính ra 2 S, 1 C nhưng kho chỉ còn 1 S, 1 C có làm quyền theo P1 trở thành 1 S, 1 C không? Vì sao?
4. Nếu một SKU có cả dòng hàng mua và dòng quà, có được gộp toàn bộ số lượng của SKU để tính Q không?
5. Tại sao giảm quyền từ 4 S, 2 C xuống 2 S, 1 C chưa đủ kết luận phải thu hồi ngay 2 S, 1 C?
6. Vì sao trả hàng sau khi chương trình kết thúc không đồng nghĩa mất toàn bộ quyền quà, và vì sao nhận lại quà không tự làm phát sinh tiền hoàn theo giá niêm yết của quà?

<details>
<summary>Đáp án gợi ý câu hỏi tự kiểm tra</summary>

1. “Từ 3” mới xác định ngưỡng bao gồm Q = 3, chưa nói số lần nhận. Chương trình một lần và chương trình cứ mỗi ba có thể cùng dùng ngưỡng 3 nhưng cho Q = 7 các kết quả khác nhau; phải chốt cơ chế và hạn mức.
2. Bảng tổng quyền dùng giá trị của bậc được chọn, không cộng các bậc thấp. Bảng tăng thêm cộng phần thưởng tại từng mốc đã vượt. Với bảng của bài và Q = 10, hai cách tương ứng cho `4 S + 1 C` hoặc `7 S + 2 C`, nên nhãn nghĩa dữ liệu là bắt buộc.
3. Không. Quyền là kết quả chính sách, còn tồn là khả năng thực hiện cam kết. P1 cần giữ đủ nên phải xử lý thiếu quà trước xác nhận, không âm thầm biến quyền bậc 6 thành phần kho đang còn.
4. Không. Phải phân biệt vai trò và nguồn quyền trước khi cộng; chỉ lượng hàng mua hợp lệ đóng góp Q trong P1. Gộp hiển thị không được xóa dấu vết để quà tự tạo thêm quà.
5. Phải biết đã giao bao nhiêu, đã thu hồi hợp lệ bao nhiêu và còn giữ chỗ chưa giao bao nhiêu. Nếu mới giao `2 S + 1 C`, lượng đó khớp quyền mới; phần giảm có thể chỉ cần giải phóng chỗ giữ, không bắt khách trả quà họ còn được hưởng.
6. Đơn đã cam kết dùng bản chính sách chốt cho đơn khi tính quyền trên lượng còn giữ, không dùng tình trạng đã hết hạn của chương trình để xóa quyền. Trong các ví dụ quà phải trả 0đ, tiếp nhận quà giải quyết nghĩa vụ hàng; khoản hoàn của hàng mua phải dựa trên tiền thực trả và chính sách hoàn, không suy ra từ giá tham chiếu quà.

</details>

## Checklist nghiệm thu

- [ ] Xác định đơn vị xét điều kiện, phạm vi cộng gộp và vai trò từng dòng; thử tách/gộp dòng cùng SKU mà Q không đổi trái chính sách.
- [ ] Ghi rõ bảng là tổng quyền hay phần tăng thêm, chọn đúng một cơ chế và kiểm chứng kết quả vượt bậc cao nhất.
- [ ] Kiểm chứng Q bằng 0, ngay dưới ngưỡng, bằng ngưỡng và trên ngưỡng; không làm tròn để khách đạt bậc.
- [ ] Với điều kiện theo thành phần, thử ca tổng số lượng đủ nhưng thiếu một SKU; không dùng tổng chia định mức thay cho đủ bộ.
- [ ] Tách hạn mức lượt/đơn/khách/chiến dịch khỏi tồn thực hiện và xác định thứ tự áp dụng bằng ví dụ.
- [ ] Lưu quyền theo SKU hoặc suất lựa chọn, phiên bản giỏ và chính sách; không tính dòng quà lại vào Q.
- [ ] Đối chiếu số phải trả trên dòng và tổng đơn: quà 0đ không cộng giá tham chiếu, phí chỉ đổi theo chính sách đã chốt.
- [ ] Chạy ca hai khách tranh quà hoặc hàng mua cuối cùng: tối đa một cam kết tiêu thụ cùng đơn vị tồn, không để giữ chỗ mồ côi.
- [ ] Chạy yêu cầu đặt cùng mã/cùng nội dung và cùng mã/khác nội dung: không cấp lặp, không đổi căn cứ cam kết bằng mã cũ.
- [ ] Kiểm chứng hết hạn giữ rồi thanh toán đến muộn: tái kiểm tra hoặc vào ngoại lệ, không hứa quà vượt tồn.
- [ ] Với hủy/trả một phần, tính quyền mới rồi đối chiếu riêng đã giao, thu hồi hợp lệ và chưa giao; không thu hồi phần khách vẫn được hưởng hoặc nhập tồn từ quà chưa nhận.
- [ ] Chạy hai lần trả nối tiếp và một lần gửi lại: lượng còn giữ, nghĩa vụ quà và tiền hoàn nhất quán; phân biệt chờ duyệt, đã duyệt và đã chuyển hoàn thành công.

## Ghi nhớ

Bảng bậc chỉ tính được khi đã chốt **đếm gì, theo cơ chế nào và giới hạn ở đâu**. Kết quả quyền theo từng SKU phải đi cùng khả năng giữ chỗ và lịch sử thực hiện; khi đơn thay đổi, chỉ xử lý đúng chênh lệch còn lại, không cấp quà hoặc hoàn tiền thêm vì cùng một yêu cầu đến lần nữa.

## Tài liệu tham khảo

Các nguồn dưới đây là tài liệu chính thức để đối chiếu mô hình và giới hạn của từng nền tảng. P1, P4, các bậc, cách thu hồi quà và chính sách hoàn trong bài là giả định đào tạo; không suy chúng thành hành vi mặc định của các sản phẩm này.

1. [Shopify Help Center — Buy X get Y discounts](https://help.shopify.com/en/manual/discounts/discount-types/buy-x-get-y): Tra cứu tách lượng hàng mua, lượng hàng được ưu đãi và giới hạn số lần áp dụng trên một đơn; lưu ý nền tảng có yêu cầu riêng về việc thêm mặt hàng quà vào giỏ.
2. [Adobe Commerce — Cart price rule example: buy this get that](https://experienceleague.adobe.com/en/docs/commerce-admin/marketing/promotions/cart-rules/price-rules-cart-buy-this-get-that): Đối chiếu bước số lượng mua, lượng miễn phí, giới hạn và phạm vi SKU; không bê nguyên trường cấu hình của nền tảng thành công thức nghiệp vụ đa SKU trong bài.
3. [commercetools — Cart Discounts](https://docs.commercetools.com/api/projects/cartDiscounts): Tra cứu `CartDiscountValueGiftLineItem`, dòng quà và liên kết nguồn giảm giá; cơ chế thêm một dòng quà của API có ràng buộc riêng, không mặc nhiên hỗ trợ mọi bảng bậc nhiều quà trong ví dụ.
