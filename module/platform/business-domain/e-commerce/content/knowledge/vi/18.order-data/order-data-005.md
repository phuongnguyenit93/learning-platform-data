# Phân biệt số lượng đặt, xác nhận, giữ chỗ, giao, hủy và trả

> **Trọng tâm bài học:** Phân biệt phạm vi đặt và xác nhận lũy kế với giữ chỗ đang hiệu lực, giao thành công, hủy hoàn tất và nhận trả trên từng dòng đơn. **Nguyên tắc cốt lõi:** Chỉ đối soát những ngăn loại trừ nhau tại cùng phiên bản; phần trả nằm trên lịch sử đã giao, còn quyền hoàn tiền và khả năng bán lại phải được kiểm tra riêng.

## Mục tiêu học tập

Sau bài học, người học có thể:

- **Phân loại** sáu chỉ tiêu theo mốc nghiệp vụ, đơn vị đo và tính chất tức thời hoặc lũy kế.
- **Tính toán và đối soát** các ngăn chưa xác nhận, chờ tồn, giữ chỗ, đang giao, đã giao và hủy của một dòng có giao hoặc trả từng phần.
- **Thiết kế** quy tắc chuyển số lượng để không cấp trùng chiếc tồn cuối, không nhân nghĩa vụ khi gửi lại yêu cầu và không tiêu thụ đồng thời một phần hàng cho hủy lẫn giao.
- **Kiểm chứng** quyền trả, căn cứ hoàn và tồn sau trả bằng dữ kiện từng phần hàng thay vì suy từ nhãn trạng thái chung.
- **Xây dựng** ảnh chụp đối soát và tiêu chí Given–When–Then có đầu vào, kết quả số lượng và kết quả quyền lợi khách hàng xác định được.

Trong một đơn thương mại điện tử, khách đặt 10 sản phẩm không có nghĩa cửa hàng đã xác nhận 10 sản phẩm, kho đang giữ 10 sản phẩm hay khách đã nhận đủ 10 sản phẩm. Một dòng đơn có thể đồng thời có phần đã giao, phần đang giữ chỗ và phần đã hủy. Một phần của số đã giao lại có thể được trả về sau đó.

Bài học này thuộc chương **Dữ liệu đơn hàng**, tập trung vào cách diễn giải và đối soát số lượng trên **từng dòng đơn hàng**. Mục tiêu là xác định đúng phần nghĩa vụ còn phải thực hiện, lượng tồn đang bị chiếm dụng và số lượng có thể làm căn cứ hủy hoặc trả. Giá, ưu đãi, thanh toán và vận chuyển chỉ được xét tại những điểm làm thay đổi nghĩa vụ đơn hàng hoặc quyền lợi khách hàng.

## 1. Sáu con số không phải sáu ngăn để cộng lại

Sáu nhãn đặt, xác nhận, giữ chỗ, giao, hủy và trả mô tả các khía cạnh khác nhau:

- **Đặt** và **xác nhận** chủ yếu mô tả phạm vi yêu cầu và phạm vi cam kết đã được chấp nhận.
- **Giữ chỗ** mô tả một trạng thái phân bổ tồn kho còn hiệu lực tại thời điểm quan sát.
- **Giao** mô tả kết quả đã thực hiện thành công, theo mốc giao được định nghĩa rõ.
- **Hủy** mô tả phần nghĩa vụ chấm dứt mà chưa giao thành công.
- **Trả** mô tả dòng hàng quay về sau một lần giao thành công, theo mốc trả được định nghĩa rõ.

Vì các tập này có thể bao hàm hoặc chồng lấn theo lịch sử, phép tính sau không có ý nghĩa nghiệp vụ:

```text
Tổng đơn = đặt + xác nhận + giữ chỗ + giao + hủy + trả
```

Một sản phẩm đã giao thường cũng từng được đặt, xác nhận và giữ chỗ. Nếu sau đó được trả về, sản phẩm đó xuất hiện trong cả số giao lũy kế lẫn số trả lũy kế. Đây không phải lỗi trùng dữ liệu; lỗi nằm ở việc cộng những thước đo không cùng loại.

### 1.1. Đơn vị phân tích bắt buộc

Mỗi số lượng phải gắn với ít nhất:

| Thuộc tính | Lý do cần có |
|---|---|
| Mã đơn và mã dòng đơn | Hai dòng cùng SKU có thể có giá, ưu đãi hoặc quyền trả khác nhau |
| SKU hoặc biến thể, cấu hình bộ sản phẩm nếu có | Không lấy hàng màu khác hoặc cấu hình khác để bù số lượng |
| Đơn vị tính | Không cộng 2 hộp với 3 chiếc nếu chưa có quy đổi hợp lệ |
| Phiên bản phạm vi đặt hàng | Phân biệt đơn ban đầu với lần khách sửa số lượng |
| Thời điểm chốt hoặc phiên bản dữ liệu | Không ghép số giao mới với số giữ chỗ từ một ảnh chụp cũ |
| Ngữ nghĩa của chỉ tiêu | Ví dụ: giao cho hãng vận chuyển hay giao thành công cho khách |

Trong bài, các ví dụ dùng sản phẩm đếm được, đơn vị **chiếc**, số lượng nguyên không âm. Không có thay thế SKU, đổi đơn vị hay sửa số lượng đặt sau khi tạo dòng. Đây là giả định của mô hình giảng giải, không phải quy tắc bắt buộc cho mọi cửa hàng.

### 1.2. Phân biệt số tích lũy với số đang có hiệu lực

- “Đã giao 4 chiếc” là một kết quả lũy kế. Khi khách trả 1 chiếc, lịch sử giao thành công vẫn là 4 chiếc.
- “Đang giữ chỗ 1 chiếc” là số tức thời. Khi bàn giao chiếc đó cho hãng vận chuyển, số giữ chỗ giảm.
- “Đã xác nhận 8 chiếc” trong bài là số lượng từng được chấp nhận trong phạm vi dòng, không phải số lượng vẫn đang chờ giao.

Vì vậy, báo cáo phải ghi rõ **giao lũy kế**, **giữ chỗ đang hiệu lực**, **xác nhận lũy kế** thay vì dùng ba cột có tên mơ hồ như “số lượng xử lý”.

## 2. Từ điển nghiệp vụ cho từng số lượng

Các ký hiệu dưới đây được sử dụng nhất quán trong toàn bài. Một hệ thống khác có thể chọn mốc khác, nhưng phải đổi tên và công thức tương ứng.

### 2.1. Số lượng đặt: `Q_dat`

Là số lượng trong yêu cầu tạo dòng đơn **đã được hệ thống tiếp nhận thành công**. Giỏ hàng đang có 10 chiếc nhưng chưa tạo được đơn không tạo ra `Q_dat = 10` trong dữ liệu đơn hàng.

Trong mô hình không sửa dòng của bài, `Q_dat` được giữ nguyên để bảo toàn dấu vết yêu cầu ban đầu. Hủy 2 chiếc không làm `Q_dat` từ 10 thành 8. Nếu nghiệp vụ cho sửa đơn, cần lưu phiên bản hoặc lượng điều chỉnh riêng, không âm thầm ghi đè làm mất căn cứ so sánh.

Khách bấm đặt hàng hai lần với cùng khóa chống tạo trùng của cùng một yêu cầu vẫn chỉ tạo một đơn và một `Q_dat`. Hai lần mua thật sự độc lập phải có hai định danh yêu cầu khác nhau.

### 2.2. Số lượng xác nhận: `Q_xn`

Là số lượng trong dòng mà bên bán **đã chấp nhận thực hiện**. Trong bài, đây là phạm vi được xác nhận lũy kế, tính theo phần số lượng duy nhất, không phải tổng số lần gọi thao tác xác nhận.

Ví dụ, đơn đặt 10 chiếc, khách hủy 2 chiếc trước xác nhận, bên bán xác nhận 8 chiếc còn lại: `Q_xn = 8`. Sau đó hủy thêm 1 chiếc đã xác nhận thì `Q_xn` vẫn là 8; phần hủy sau xác nhận được theo dõi riêng.

Không suy ra xác nhận chỉ từ:

- Thanh toán thành công: doanh nghiệp có thể thu tiền trước rồi mới kiểm tra khả năng thực hiện.
- Giữ chỗ thành công: một số luồng giữ tạm tồn trước khi nhận đơn chính thức.
- Mã đơn được tạo: tạo bản ghi không đồng nghĩa bên bán đã cam kết giao.

Bài chọn luồng **xác nhận rồi mới giữ chỗ**. Nếu hệ thống thực tế giữ tạm ở bước thanh toán, cần có loại giữ chỗ tiền đơn riêng, không nhập nó vào chỉ tiêu giữ chỗ của dòng đơn chưa tồn tại.

### 2.3. Số lượng giữ chỗ: `Q_giu`

Là số lượng đã được phân bổ cho dòng đơn, **vẫn đang có hiệu lực** và chưa chuyển sang phần đã bàn giao vận chuyển. Có thể tổng hợp từ nhiều kho hoặc nhiều bản ghi giữ chỗ, nhưng phải loại bản ghi hết hạn, giải phóng hoặc đã tiêu thụ.

Ví dụ, từng giữ 7 chiếc, đã chuyển 5 chiếc sang vận chuyển và giải phóng 1 chiếc do hủy: hiện chỉ còn `Q_giu = 1`, không phải 7.

Phân biệt ba điều:

1. **Tồn vật lý:** hàng đang ở một vị trí kho.
2. **Tồn có thể hứa bán:** phần còn có thể phân bổ theo chính sách tồn.
3. **Giữ chỗ của dòng đơn:** phần quyền phân bổ đang thuộc dòng cụ thể.

Hàng đang đóng gói có thể vẫn là giữ chỗ nếu chưa qua mốc tiêu thụ giữ chỗ đã thống nhất. Không trừ giữ chỗ ở bước tạo nhãn giao hàng nếu nhãn còn có thể bị hủy mà hàng chưa rời trách nhiệm của kho.

### 2.4. Số lượng giao: `Q_giao`

Trong bài, là số lượng **đã giao thành công cho khách**, lũy kế theo những phần hàng khác nhau. Mốc này không phải tạo vận đơn, xuất kho hoặc hãng vận chuyển nhận kiện.

Cần một chỉ tiêu hỗ trợ `Q_dang_giao` cho phần đã bàn giao vận chuyển nhưng chưa giao thành công hoặc chốt kết quả thất bại. Khi một chiếc được bàn giao, nó rời `Q_giu` và vào `Q_dang_giao`. Khi giao thành công, nó rời `Q_dang_giao` và vào `Q_giao`.

Thông báo “kiện đã giao” chỉ được quy ra số lượng dòng khi có danh sách hàng trong kiện và biết kiện có được giao đủ hay không. Một đơn có hai kiện không được đánh dấu giao đủ chỉ vì một vận đơn báo hoàn tất.

### 2.5. Số lượng hủy: `Q_huy`

Là phần số lượng đã **chấm dứt nghĩa vụ giao theo quyết định hủy cuối cùng**, trước khi có giao thành công cho phần đó. Yêu cầu hủy đang chờ kiểm tra chưa phải số hủy hoàn tất.

Cần tách ít nhất:

- `Q_huy_truoc_xn`: hủy trước khi bên bán xác nhận.
- `Q_huy_sau_xn`: hủy sau xác nhận, trong phạm vi còn được hủy.

```text
Q_huy = Q_huy_truoc_xn + Q_huy_sau_xn
```

Một yêu cầu hủy 3 chiếc có thể chỉ được chấp nhận 1 chiếc vì 2 chiếc còn lại đã qua mốc không cho hủy trực tiếp. Khi đó `Q_huy` chỉ tăng 1, không tăng 3. Phần từ chối hủy phải có lý do và lựa chọn xử lý phù hợp, không bị biến mất khỏi nghĩa vụ giao.

Trong các bảng số liệu chính, hủy sau xác nhận chỉ xảy ra trước bàn giao vận chuyển. Tình huống yêu cầu hủy khi hàng đang giao được phân tích riêng ở mục 8 để không áp dụng sai công thức của luồng đơn giản.

### 2.6. Số lượng trả: `Q_tra`

Trong bài, là số lượng **đã nhận vật lý từ khách trả về**, liên kết được với phần đã giao thành công trước đó. Không dùng cùng chỉ tiêu này cho:

- Số khách vừa yêu cầu trả.
- Số đã được cho phép gửi trả.
- Số đang trên đường trả.
- Số đã kiểm tra đạt điều kiện hoàn tiền.
- Số đã hoàn tiền hoặc đã nhập lại kho bán được.

Những đại lượng trên có quan hệ nhưng không đồng nhất. Nhận lại 1 chiếc không có nghĩa chiếc đó bán tiếp được; hoàn tiền cho 1 chiếc cũng có thể được duyệt trước khi kho nhận hàng theo một chính sách riêng.

Hàng giao thất bại rồi hãng vận chuyển hoàn về là **hoàn về do chưa giao thành công**, không phải khách trả sau mua theo định nghĩa `Q_tra` này. Nếu giao diện gọi cả hai là “hàng hoàn”, dữ liệu gốc vẫn cần phân loại để không làm sai tỷ lệ trả sau bán.

## 3. Mô hình đối soát: thêm các ngăn hỗ trợ còn thiếu

Chỉ có sáu số trong tiêu đề chưa đủ để chỉ ra toàn bộ phần đang chờ xử lý. Cần biết số chưa xác nhận, số đã xác nhận nhưng chưa có tồn, và số đang vận chuyển.

### 3.1. Các ngăn loại trừ nhau trong luồng cơ sở

| Ký hiệu | Nghĩa | Loại |
|---|---|---|
| `U` | Chưa xác nhận và chưa hủy | Tức thời |
| `A` | Đã xác nhận, còn phải giao, chưa giữ chỗ và chưa bàn giao | Tức thời |
| `R` | Đang giữ chỗ, chưa bàn giao | Tức thời; bằng `Q_giu` |
| `T` | Đã bàn giao, chưa chốt giao thành công | Tức thời; bằng `Q_dang_giao` |
| `D` | Đã giao thành công lũy kế | Lũy kế; bằng `Q_giao` |
| `C0` | Hủy trước xác nhận | Lũy kế; bằng `Q_huy_truoc_xn` |
| `C1` | Hủy sau xác nhận | Lũy kế; bằng `Q_huy_sau_xn` |

Ở mô hình cơ sở, một đơn vị số lượng thuộc đúng một trong `U`, `A`, `R`, `T`, `D`, `C0`, `C1`. Phần trả là một lớp theo dõi trên `D`, không phải ngăn thứ tám để cộng thêm vào phương trình này.

```text
Q_dat = U + C0 + Q_xn
Q_xn  = A + R + T + D + C1

Suy ra:
Q_dat = U + A + R + T + D + C0 + C1
       = U + A + Q_giu + Q_dang_giao + Q_giao + Q_huy
```

Các phương trình này áp dụng cho cùng dòng, cùng đơn vị, cùng phiên bản, cùng mốc dữ liệu và luồng chưa mở rộng thêm các kết cục khác. Nếu có từ chối đơn, thay thế sản phẩm hoặc thất bại giao cuối cùng được ghi thành một loại riêng, phải thêm ngăn tương ứng trước khi đối soát.

### 3.2. Những điều kiện đúng trong phạm vi đã nêu

```text
0 <= Q_xn <= Q_dat
0 <= C0 <= Q_dat
0 <= C1 <= Q_xn
0 <= Q_tra <= Q_giao
Q_huy + Q_giao <= Q_dat
Q_giu + Q_dang_giao + Q_giao + C1 <= Q_xn
```

Dấu `<=` cuối trở thành `=` khi `A = 0`. Chênh lệch không nhất thiết là thiếu dữ liệu; nó có thể là phần đã xác nhận nhưng còn chờ phân bổ tồn.

Số lượng còn phải hoàn thành giao trong luồng cơ sở:

```text
Q_con_nghia_vu_giao = U + A + R + T
                    = Q_dat - Q_huy - Q_giao
```

Trong đó `U` là yêu cầu chưa được quyết định, không phải cam kết giao đã xác nhận. Khi nói về **cam kết giao còn mở của bên bán**, dùng:

```text
Q_cam_ket_chua_giao = A + R + T
                    = Q_xn - C1 - Q_giao
```

Số lượng đã giao mà chưa nhận trả về:

```text
Q_giao_chua_tra_ve = Q_giao - Q_tra
```

Tên này chỉ nói về luồng hàng. Nó không tự chứng minh khách hài lòng, tiền đã thu, hạn trả đã hết hay khách không còn quyền khiếu nại.

### 3.3. Những công thức dễ nhầm

| Công thức nhầm | Vì sao sai | Cách thay thế |
|---|---|---|
| Còn phải giao = đặt − hủy − trả | Trả có thể nằm trong phần đã giao; còn thiếu trừ giao | Dùng đặt − hủy − giao trong luồng cơ sở |
| Giữ chỗ = đặt − giao | Bỏ qua chưa xác nhận, hủy, chờ tồn và đang vận chuyển | Lấy các phân bổ còn hiệu lực của dòng |
| Xác nhận = giữ chỗ | Xác nhận có thể trước phân bổ; giữ chỗ là số tức thời | Quản lý hai mốc và hai chỉ tiêu riêng |
| Giao ròng = giao − hủy − trả | Hủy đã là phần chưa giao; trừ thêm vào giao gây giảm hai lần | Giao chưa trả về = giao − trả |
| Tổng trả = yêu cầu trả + nhận trả | Cùng một phần hàng có thể ở cả hai bước lịch sử | Tách yêu cầu, đang xử lý và đã nhận |
| Trả 1 thì cộng tồn bán được 1 | Hàng trả có thể hỏng, sai hàng hoặc chờ kiểm tra | Chỉ tăng tồn bán được sau quyết định xử lý phù hợp |

## 4. Ví dụ hoàn chỉnh: một dòng 10 chiếc

Đơn `DH-2401`, dòng `L01`, SKU `BINH-750-XANH`, đơn vị chiếc. Khách đặt 10 chiếc. Các tình huống sau là **các bước liên tiếp của cùng một lịch sử**, không phải các ca độc lập.

### 4.1. Nhật ký biến động số lượng

| Bước | Sự kiện đã hoàn tất | `U` | `A` | `R` | `T` | `D` | `C0` | `C1` | `Q_tra` |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|
| 0 | Tiếp nhận yêu cầu đặt 10 | 10 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| 1 | Hủy 2 trước xác nhận | 8 | 0 | 0 | 0 | 0 | 2 | 0 | 0 |
| 2 | Xác nhận 8 còn lại | 0 | 8 | 0 | 0 | 0 | 2 | 0 | 0 |
| 3 | Giữ chỗ 7 | 0 | 1 | 7 | 0 | 0 | 2 | 0 | 0 |
| 4 | Bàn giao vận chuyển 5 | 0 | 1 | 2 | 5 | 0 | 2 | 0 | 0 |
| 5 | Giao thành công 4 trong 5 | 0 | 1 | 2 | 1 | 4 | 2 | 0 | 0 |
| 6 | Hủy 1 đang chờ tồn và 1 đang giữ | 0 | 0 | 1 | 1 | 4 | 2 | 2 | 0 |
| 7 | Khách yêu cầu trả 2 đã nhận | 0 | 0 | 1 | 1 | 4 | 2 | 2 | 0 |
| 8 | Kho nhận được 1 trong 2 chiếc xin trả | 0 | 0 | 1 | 1 | 4 | 2 | 2 | 1 |

Ở mọi bước, tổng bảy cột `U + A + R + T + D + C0 + C1` bằng 10. Cột `Q_tra` không được cộng vào tổng đó vì chiếc trả về đã nằm trong `D`.

Sau bước 8, sáu chỉ tiêu chính là:

| Chỉ tiêu | Giá trị | Diễn giải |
|---|---:|---|
| Đặt | 10 | Yêu cầu ban đầu đã tiếp nhận |
| Xác nhận | 8 | Bên bán từng chấp nhận 8 chiếc |
| Giữ chỗ hiện tại | 1 | Còn 1 chiếc được phân bổ tại kho, chưa bàn giao |
| Giao thành công lũy kế | 4 | Khách đã nhận thành công 4 chiếc |
| Hủy hoàn tất | 4 | Gồm 2 trước và 2 sau xác nhận |
| Nhận trả về lũy kế | 1 | Một chiếc trong số 4 đã giao đã quay về |

Tổng sáu con số là 28, nhưng đơn vẫn chỉ đặt 10 chiếc. Đây là ví dụ trực tiếp cho việc không được cộng các cột lịch sử với trạng thái hiện thời.

### 4.2. Các câu hỏi thực tế phải trả lời được

**Còn bao nhiêu chiếc chưa giao và chưa hủy?** Hai chiếc: 1 giữ chỗ và 1 đang giao.

**Khách đang có bao nhiêu chiếc đã giao mà chưa nhận trả về?** Ba chiếc theo dữ liệu hàng hóa: `4 − 1 = 3`. Hệ thống không suy diễn vị trí thực tế của chúng nếu khách đã gửi chiếc thứ hai nhưng kho chưa nhận.

**Có thể cho hủy ngay cả 2 chiếc chưa giao không?** Không tự suy ra. Chiếc đang giữ chỗ có thể còn được hủy theo chính sách; chiếc đang giao cần kiểm tra mốc chặn hủy, khả năng chặn giao và phương án thu hồi.

**Yêu cầu trả 2 chiếc đã hoàn tất chưa?** Chưa. Mới nhận về 1 chiếc. Cần phân biệt phần chưa gửi, đang vận chuyển trả và phần bị thiếu khi nhận kiện bằng các dữ liệu hỗ trợ.

**Đơn đã xong chưa?** Chưa thể kết luận từ cờ “đã giao một phần”. Vẫn còn 2 chiếc chưa có kết quả cuối, một yêu cầu trả đang mở và có thể còn nghĩa vụ hoàn tiền.

### 4.3. Hoàn tất lịch sử và sản phẩm đầu ra

Các bước 0–8 là đầu vào đã có ở trên. Để đi hết một ca từ đặt hàng đến giao, trả một phần và giải quyết tiền, bổ sung **cùng lịch sử**, không tạo đơn mới. Áp dụng giá trị lịch sử 114.000 đồng/chiếc và toàn bộ giả định về giá, ưu đãi, thu tiền ở mục 10.1. Tại bước 8 chưa có giao dịch hoàn nào thành công; hai chiếc khách xin trả đều thuộc bốn chiếc đã giao trước đó, không thuộc các lần giao bổ sung dưới đây.

| Bước tiếp theo | Sự kiện hoàn tất | `R` | `T` | `D` | `C0` | `C1` | `Q_tra` |
|---|---|---:|---:|---:|---:|---:|---:|
| 9 | Giao thành công chiếc còn đang đi | 1 | 0 | 5 | 2 | 2 | 1 |
| 10 | Bàn giao chiếc còn giữ chỗ | 0 | 1 | 5 | 2 | 2 | 1 |
| 11 | Giao thành công chiếc vừa bàn giao | 0 | 0 | 6 | 2 | 2 | 1 |
| 12 | Nhận đúng chiếc thứ hai của yêu cầu trả đang mở | 0 | 0 | 6 | 2 | 2 | 2 |
| 13 | Hoàn tất kiểm tra; duyệt hoàn chiếc trả thứ hai, giữ quyết định của chiếc thứ nhất | 0 | 0 | 6 | 2 | 2 | 2 |
| 14 | Hoàn thành các giao dịch hoàn cho 4 chiếc hủy và 2 chiếc trả | 0 | 0 | 6 | 2 | 2 | 2 |

Ở tất cả các bước bổ sung, `U = A = 0`, `Q_dat = 10`, `Q_xn = 8`. Tại bước 13, một chiếc trả được phép bán lại, chiếc còn lại bị cách ly do lỗi nhưng vẫn được hoàn đủ theo chính sách hàng lỗi của ca mẫu. Bởi vậy tổng tăng tồn bán được do trả chỉ là **1**, không phải 2; đây không phải tồn bán được cuối cùng của cả kho.

**Phiếu đối soát đầu ra bàn giao cho vận hành và kiểm thử:**

| Hạng mục | Kết quả chốt của `DH-2401/L01` | Căn cứ và giới hạn |
|---|---|---|
| Phạm vi | SKU `BINH-750-XANH`, chiếc, phiên bản dòng không sửa | Cùng ảnh chụp sau bước 14; các sự kiện 0–14 đã ghép đủ |
| Sáu chỉ tiêu | Đặt 10; xác nhận 8; giữ chỗ 0; giao lũy kế 6; hủy 4; nhận trả 2 | Giữ nguyên lịch sử đặt, xác nhận và giao |
| Bảo toàn | `10 = 0 + 0 + 0 + 0 + 6 + 2 + 2`; `8 = 0 + 0 + 0 + 6 + 2` | Phương trình thứ nhất gồm `U,A,R,T,D,C0,C1`; thứ hai không có `U,C0` |
| Nghĩa vụ giao | Còn mở 0; giao chưa nhận trả 4 | `10 − 4 − 6 = 0`; `6 − 2 = 4` |
| Quyền trả của yêu cầu đã nêu | Hai chiếc đã xử lý; không còn phần đang giữ cho chính yêu cầu này | Không kết luận bốn chiếc còn lại đã hết quyền trả hoặc khiếu nại |
| Quyền hoàn | `(4 + 2) × 114.000 = 684.000 đồng` | Tách 456.000 đồng hủy và 228.000 đồng trả; không hoàn hai lần cùng phần |
| Tiền đã hoàn thành công | 684.000 đồng; tiền thu ròng còn 456.000 đồng | Chỉ ghi sau xác nhận giao dịch bước 14; `1.140.000 − 684.000 = 456.000` |
| Xử lý hàng trả | Nhận 2, bán lại được 1, cách ly 1 | Không làm giảm `D`; không nhập hàng cách ly vào tồn bán được |

Phiếu này là sản phẩm nghiệp vụ của ca mẫu, không phải mẫu kế toán doanh thu. Phạm vi ca đã xử lý xong các lần giao, yêu cầu trả và khoản hoàn được nêu; không có nghĩa mọi quyền hậu mãi tương lai của đơn đã chấm dứt.

### 4.4. Quy tắc nghiệm thu và lý do thiết kế

| Mã | Given — Dữ kiện | When — Hành động | Then — Kết quả phải kiểm chứng |
|---|---|---|---|
| VD-01 | Bước 8 có `R=1,T=1,D=4,Q_tra=1` | Chiếc đang giao được giao thành công | `T=0,D=5,R=1`; không tăng `Q_tra` và không tự đóng khoản hoàn |
| VD-02 | Bước 11 có `D=6,Q_tra=1`; quyền của chiếc trả thứ hai vẫn đang được giữ | Nhận đúng chiếc trả thứ hai, có tham chiếu lần giao nguồn | `Q_tra=2,D=6`; chuyển đúng một quyền từ đang giữ sang đã tiêu thụ |
| VD-03 | Phiếu nhận trả ở bước 12 đã được ghi nhận | Cùng kết quả nhận được gửi lại, kể cả đổi mã thông báo nhưng cùng khóa nghiệp vụ | `Q_tra` vẫn 2; không duyệt thêm 114.000 đồng cho cùng chiếc |
| VD-04 | Tại trước bước 12, kho nhận một vật phẩm không khớp dòng thay vì chiếc cần trả | Đối chiếu kiện với dòng và phần giao nguồn | Giữ `Q_tra=1` cho dòng này, mở ngoại lệ hàng sai; không hoàn tự động cho vật phẩm lạ |
| VD-05 | Đã nhận đủ hai chiếc; một chiếc bị lỗi | Quyết định hoàn đủ nhưng chỉ một chiếc đạt điều kiện bán lại | Quyền hoàn cho trả là 228.000 đồng; tồn bán được chỉ tăng 1, hàng cách ly vẫn truy vết được |
| VD-06 | Đã duyệt tổng hoàn 684.000 đồng; chưa hoàn khoản nào | Giao dịch hoàn chưa thành công hoặc thất bại thay cho bước 14 | Tiền đã hoàn thành công vẫn 0; còn nghĩa vụ hoàn 684.000 đồng; không công bố tiền thu ròng 456.000 đồng như đã hoàn xong |

VD-04 và VD-06 là **nhánh ngoại lệ độc lập tại mốc đã chỉ định**, không cộng nối vào bảng kết quả cuối của nhánh thành công.

Bốn quyết định thiết kế cần giữ khi áp dụng:

1. **Chọn ngăn loại trừ nhau cho bảo toàn, giữ chỉ tiêu lịch sử để giải thích.** Vì một chiếc trả vẫn từng được giao, đưa `Q_tra` vào tổng bảy ngăn sẽ đếm lại chính chiếc đó; tách lớp trả giúp vừa khớp 10 chiếc gốc vừa đo được trả sau bán.
2. **Giữ tham chiếu đến phần hàng và hành động nguồn.** Vì một mã thông báo mới có thể chỉ là gửi lại cùng phiếu nhận, cần chống trùng ở khóa nghiệp vụ; nếu chỉ nhìn `eventId`, hệ thống có thể tăng cả trả lẫn quyền hoàn hai lần.
3. **Tách chất lượng hàng, quyền được hoàn và giao dịch tiền.** Vì hàng lỗi vẫn có thể được hoàn theo chính sách nhưng không bán lại được, ba kết quả phải có quyết định và bằng chứng riêng; không dùng một cờ “đã xử lý” thay cả ba.
4. **Chốt ảnh dữ liệu và trạng thái còn mở.** Vì cùng dòng có thể còn một chiếc đang giao hoặc một khoản hoàn thất bại, điều kiện đóng ca phải xét nghĩa vụ thực tế; nhãn “đã giao một phần” hoặc “đã trả” không đủ để kết luận đã xong.

## 5. Chuyển trạng thái phải bảo toàn số lượng

Một hành động hợp lệ là chuyển số lượng giữa các ngăn hoặc bổ sung lịch sử được xác định rõ, không phải sửa tùy ý sáu cột.

### 5.1. Ma trận tác động trong luồng cơ sở

| Hành động với `n` chiếc | Điều kiện chính | Biến động |
|---|---|---|
| Xác nhận | `n <= U` | `U -= n`, `A += n`, `Q_xn += n` |
| Hủy trước xác nhận | `n <= U` | `U -= n`, `C0 += n` |
| Giữ chỗ | `n <= A`, có tồn có thể phân bổ | `A -= n`, `R += n` |
| Hết hạn hoặc giải phóng giữ chỗ để chờ lại | `n <= R`, chưa bàn giao | `R -= n`, `A += n` |
| Bàn giao vận chuyển | `n <= R`, đúng hàng trong kiện | `R -= n`, `T += n` |
| Giao thành công | `n <= T`, chưa ghi nhận thành công cho phần đó | `T -= n`, `D += n` |
| Hủy phần chờ tồn | `n <= A`, hủy được chấp nhận | `A -= n`, `C1 += n` |
| Hủy phần giữ chỗ | `n <= R`, chưa vượt mốc chặn | `R -= n`, `C1 += n`; giải phóng đúng phân bổ |
| Nhận hàng khách trả | Thuộc phần đã giao và chưa nhận trả trùng | `Q_tra += n`; không giảm `D` |

Khi giữ chỗ hết hạn, đơn không mặc nhiên bị hủy. Nếu doanh nghiệp muốn tự hủy khi hết hạn, đó là một quyết định nghiệp vụ tiếp theo, có điều kiện và thông báo riêng.

### 5.2. Sơ đồ khái niệm

```mermaid
flowchart LR
    U[Chưa xác nhận] -->|Chấp nhận| A[Đã xác nhận, chờ tồn]
    U -->|Hủy trước xác nhận| C0[Hủy trước xác nhận]
    A -->|Phân bổ thành công| R[Giữ chỗ hiệu lực]
    R -->|Hết hạn, tiếp tục chờ| A
    R -->|Bàn giao vận chuyển| T[Đang giao]
    T -->|Khách nhận thành công| D[Đã giao lũy kế]
    A -->|Hủy được chấp nhận| C1[Hủy sau xác nhận]
    R -->|Hủy và giải phóng| C1
    D -.->|Theo dõi riêng phần hàng quay về| RT[Đã nhận trả]
```

Mũi tên nét đứt không biểu thị chuyển toàn bộ số đã giao sang một trạng thái loại trừ. Nó bổ sung lịch sử trả gắn với phần đã giao; `D` vẫn giữ nguyên. Sơ đồ không thể hiện mọi nhánh thất bại vận chuyển, hoàn tiền hay đổi hàng.

### 5.3. Không cập nhật hai đầu lệch nhau

Nếu hủy 1 chiếc giữ chỗ nhưng chỉ tăng `C1` mà không giảm `R`, tổng ngăn tăng từ 10 lên 11. Nếu chỉ giảm `R` mà không tăng `C1` hoặc `A`, một chiếc biến mất khỏi nghĩa vụ.

Ở mức yêu cầu nghiệp vụ, kết quả hủy phải có định danh, phần số lượng bị tác động và trạng thái hoàn tất nhất quán. Nếu đơn hàng và kho cập nhật bất đồng bộ, cần theo dõi **giải phóng tồn đang chờ xác nhận**, cơ chế xử lý lại và đối soát. Không hiển thị rằng tồn đã sẵn sàng bán lại khi kho chưa thực sự ghi nhận giải phóng.

Cũng không dùng một ảnh chụp từ đơn hàng sau hủy và một ảnh chụp từ kho trước hủy để kết luận ngay có sai phạm bảo toàn. Trước hết phải xác định điểm chốt dữ liệu và độ trễ được phép.

## 6. Từ giỏ hàng sang đơn: giữ đúng phạm vi yêu cầu

Trong giỏ hàng, số lượng thường là ý định có thể sửa liên tục. Khi tạo đơn, hệ thống cần chốt phiên bản đầu vào: dòng hàng, số lượng, đơn vị, giá áp dụng, ưu đãi và các điều kiện mua liên quan.

### 6.1. Ví dụ thiếu tồn tại thời điểm đặt

Giỏ có 3 chiếc, tồn có thể phân bổ chỉ còn 2. Có thể lựa chọn một trong các chính sách sau:

| Chính sách | Kết quả đúng về dữ liệu |
|---|---|
| Không cho tạo đơn thiếu tồn | Không tạo dòng đặt 3 rồi âm thầm lưu thành 2; trả kết quả để khách xác nhận lại |
| Cho khách chấp nhận giảm còn 2 | Tạo đơn từ phiên bản giỏ đã được khách chấp nhận là 2 |
| Cho phép đặt chờ | Có thể nhận `Q_dat = 3`, sau xác nhận và phân bổ vẫn còn phần `A` chờ tồn |
| Cho xác nhận từng phần | Ghi rõ phần xác nhận và phần chưa quyết định hoặc bị từ chối theo mô hình mở rộng |

Không có một lựa chọn đúng cho mọi mô hình bán hàng. Điều bắt buộc là kết quả được ghi nhận và hiển thị đúng với điều khách đã đồng ý.

### 6.2. Khi khách sửa số lượng sau tạo đơn

Nếu cho tăng từ 3 lên 5, phải xác định đây là:

- Bổ sung 2 chiếc vào dòng theo phiên bản mới, giữ được lịch sử và điều kiện giá của phần bổ sung.
- Tạo dòng mới nếu giá, thuế, ưu đãi hoặc thời gian cam kết khác.
- Hủy thay thế đơn cũ bằng đơn mới theo quy trình có kiểm soát.

Không tăng `Q_dat` mà giữ nguyên tổng tiền hoặc hạn mức ưu đãi một cách mặc định. Ngược lại, giảm số lượng sau tạo đơn phải được phân loại là sửa yêu cầu hay hủy một phần để báo cáo không đánh mất nguyên nhân.

Bài không áp dụng phương trình cho phiên bản mới nếu vẫn dùng `Q_dat` của phiên bản cũ. Điều kiện “cùng phiên bản” là một phần của phép đối soát, không phải chú thích tùy chọn.

## 7. Giữ sản phẩm cuối và xử lý yêu cầu gửi lại

### 7.1. Hai người cùng mua chiếc cuối

Giả sử tồn có thể phân bổ của một SKU là 1 chiếc, không cho bán vượt tồn. Hai dòng đơn độc lập đều yêu cầu giữ 1 chiếc.

Kết quả có thể hợp lệ là:

- Dòng thứ nhất giữ thành công: `R = 1`.
- Dòng thứ hai không giữ thành công: ở `A = 1` nếu cho chờ, hoặc bị từ chối/hủy theo quyết định đã thống nhất.
- Tổng giữ chỗ hiệu lực không vượt 1 chiếc.

Nếu cả hai đều được xác nhận trước khi phân bổ, `Q_xn` của cả hai có thể cùng bằng 1 theo chính sách đặt chờ. Điều đó không đồng nghĩa cả hai đều có giữ chỗ. Nếu lời xác nhận với khách đồng nghĩa “đã có hàng chắc chắn”, thì xác nhận phải bị ràng buộc với bảo đảm tồn tương ứng. Đây là sự thống nhất giữa lời hứa trên giao diện và dữ liệu, không chỉ là cách đặt tên cột.

Không chấp nhận giải pháp “để cả hai giữ rồi sửa sau” nếu chính sách không cho vượt tồn. Sau khi đã hứa quyền mua chiếc cuối cho hai khách, việc sửa sau có thể làm mất quyền lợi của một người.

### 7.2. Gửi lại yêu cầu không tạo thêm nghĩa vụ

Giả sử yêu cầu `REQ-81` đặt 2 chiếc đã thành công nhưng khách chưa nhận phản hồi. Khách gửi lại đúng yêu cầu với cùng khóa chống trùng.

Kết quả mong muốn:

- Trả lại cùng mã đơn hoặc cùng kết quả xử lý trước đó.
- Không tạo thêm dòng, không tăng `Q_dat`, không giữ thêm 2 chiếc và không thu tiền lần hai.
- Nếu cùng khóa nhưng số lượng đổi thành 3, không âm thầm xem là gửi lại hợp lệ. Phải báo xung đột hoặc yêu cầu tạo một yêu cầu mới theo hợp đồng giao tiếp.

Tương tự, gửi lại xác nhận, hủy, giao thành công hay nhận trả không làm tăng số lũy kế thêm lần nữa cho cùng phần hàng. Khóa chống trùng phải gắn với một hành động nghiệp vụ cụ thể, không tái sử dụng vô hạn cho mọi hành động của cùng khách.

### 7.3. Tranh chấp hủy với bàn giao

Dòng đang giữ 2 chiếc. Cùng lúc, kho chuẩn bị bàn giao 2 chiếc và khách yêu cầu hủy 1 chiếc.

Hai kết cục minh họa độc lập:

1. **Hủy thắng:** hủy 1 được chốt trước, còn 1 được phép bàn giao. Kết quả `C1 = 1`, `T = 1`, `R = 0`.
2. **Bàn giao thắng:** 2 chiếc đã qua mốc không cho hủy trực tiếp. Kết quả `T = 2`, `R = 0`; yêu cầu hủy không tự tăng `C1` và được xử lý theo luồng hàng đang giao.

Không cho kết quả `C1 = 1` đồng thời `T = 2` cho phạm vi ban đầu chỉ 2 chiếc. Tiêu chí nghiệm thu phải kiểm tra kết quả cuối, không chỉ kiểm tra từng màn hình đều báo thao tác thành công.

## 8. Vận chuyển: đừng biến hàng đang đi thành giao hoặc trả

### 8.1. Giao một phần kiện hoặc một phần đơn

Đơn có hai dòng, dòng A 3 chiếc và dòng B 2 chiếc. Kiện K1 chứa A:2; kiện K2 chứa A:1 và B:2. Khi K1 giao thành công:

- Dòng A có `Q_giao = 2`, không phải 3.
- Dòng B có `Q_giao = 0`.
- Đơn có thể mang nhãn tổng hợp “đã giao một phần”, nhưng nhãn không thay thế các số lượng dòng.

Nếu K2 được báo giao thiếu 1 chiếc B, cần ghi nhận đúng phần thành công và ngoại lệ của phần thiếu. Không mặc định nhận kiện đồng nghĩa nhận đủ từng dòng khi nghiệp vụ hỗ trợ giao thiếu.

### 8.2. Hủy khi đã bàn giao vận chuyển

Khách xin hủy không làm hàng quay về kho ngay lập tức. Cần theo dõi yêu cầu chặn giao, kết quả hãng vận chuyển và vị trí hàng.

Trong thời gian chưa có kết quả, phần hàng vẫn thuộc nhóm đang thực hiện giao hoặc nhóm ngoại lệ tương ứng, chưa được cộng vào `Q_tra` sau bán. Không giải phóng lại tồn bán được chỉ vì khách vừa bấm hủy.

Có hai cách mô hình hóa kết cục cuối, phải chọn rõ:

- **Gộp vào hủy sau xác nhận:** chỉ khi chính sách cho chốt hủy sau xử lý vận chuyển, phần chưa từng giao thành công được đưa vào `C1`; cần lưu lý do “hủy sau chặn giao/thu hồi”, không nhập vào trả sau bán. Việc tăng tồn bán được vẫn phụ thuộc kết quả nhận và kiểm tra hàng thực tế.
- **Tách kết cục chưa giao thành công:** thêm ngăn `F` như “đóng do giao thất bại”, và mở rộng phương trình thành `Q_xn = A + R + T + D + C1 + F`. Khi đó `F` không đồng thời nằm trong `C1`.

Không lấy số liệu theo cách thứ hai rồi đối soát bằng công thức thiếu `F` của cách thứ nhất. Tên trên giao diện có thể giống nhau, nhưng ánh xạ dữ liệu cần duy nhất và có tài liệu.

### 8.3. Giao thất bại rồi giao lại

Một lần giao thất bại không làm `Q_giao` tăng. Nếu cùng phần hàng được giao lại thành công, chỉ tăng theo số lượng thành công một lần. Số lần thử giao là một chỉ tiêu khác.

Nếu hàng bị mất và bên bán gửi bù 1 chiếc, cần liên kết lần gửi bù với nghĩa vụ gốc. Không tăng `Q_dat` như một lần mua mới có thu tiền nếu đó chỉ là thực hiện nghĩa vụ chưa hoàn tất. Đồng thời phải phân biệt số lượng **đã xuất vận chuyển qua các lần thử** với số lượng **đã giao thành công của dòng**; tổng lượt xuất có thể lớn hơn lượng đặt khi có gửi bù.

Nếu khách đã nhận hàng lỗi rồi được gửi thay thế, đó là luồng đổi/bảo hành theo chính sách, không được áp dụng máy móc giới hạn “tổng mọi lần giao vật lý không vượt đặt”. Bài dùng `Q_giao` cho phần nghĩa vụ mua ban đầu; các lần thay thế cần định danh riêng để không tăng doanh số mua giả.

## 9. Trả một phần: bảo toàn lịch sử giao và quyền còn lại

### 9.1. Những lớp số lượng cần tách

| Lớp dữ liệu trả | Câu hỏi trả lời |
|---|---|
| Yêu cầu trả | Khách đang đề nghị trả phần nào? |
| Quyền trả đã giữ cho yêu cầu đang mở | Phần nào chưa được phép dùng đồng thời cho yêu cầu khác? |
| Cho phép gửi trả | Bên bán đã cho phép khách gửi phần nào? |
| Đang vận chuyển trả | Phần nào đã gửi nhưng kho chưa nhận? |
| Đã nhận trả `Q_tra` | Kho đã nhận vật lý phần nào? |
| Kết quả kiểm tra | Phần nào đúng hàng, đủ điều kiện hoặc có ngoại lệ? |
| Căn cứ hoàn tiền | Bao nhiêu phần được duyệt hoàn theo chính sách? |
| Xử lý tồn sau trả | Bao nhiêu phần bán lại, cách ly, sửa chữa hoặc loại bỏ? |

Phần “quyền trả đang giữ” ở đây là kiểm soát quyền yêu cầu trả, không phải giữ chỗ tồn kho để bán. Hai loại giữ không dùng chung một cột.

### 9.2. Hai yêu cầu trả đồng thời

Khách đã nhận 3 chiếc, chưa có lần trả nào. Khách mở đồng thời hai yêu cầu, mỗi yêu cầu trả 2 chiếc.

Nếu chỉ kiểm tra từng yêu cầu riêng với điều kiện `2 <= 3`, cả hai có thể được duyệt và tổng quyền trả thành 4. Cần kiểm tra phần còn có thể dùng sau khi trừ quyền đã dành cho yêu cầu đang mở và phần đã xử lý trước đó, tránh trừ hai lần một phần đã đi qua nhiều trạng thái.

Ví dụ đơn giản, không có chính sách cho vượt quyền:

```text
Quyền trả có thể mở mới
= số lượng đủ điều kiện theo phần đã giao
  - phần quyền đã tiêu thụ cuối cùng
  - phần quyền đang bị giữ bởi các yêu cầu chưa kết thúc
```

Hai nhóm bị trừ phải loại trừ nhau. Khi một yêu cầu chuyển từ đang mở sang hoàn tất, chuyển quyền từ nhóm đang giữ sang nhóm đã tiêu thụ, không để nó nằm ở cả hai nhóm.

Nếu yêu cầu bị hủy trước khi sử dụng quyền, có thể giải phóng quyền theo chính sách. Nếu đã nhận hàng nhưng từ chối hoàn tiền, không mặc định khách được tạo vô hạn yêu cầu mới cho chính chiếc hàng đang do bên bán giữ; cần giải quyết tình trạng vật lý và quyền tiếp theo rõ ràng.

### 9.3. Nhận trả không khớp yêu cầu

Yêu cầu trả 2 chiếc SKU A, kho nhận 1 chiếc A và 1 chiếc SKU B không thuộc dòng:

- Không tăng `Q_tra` của A thêm 2 chỉ vì kiện có 2 vật phẩm.
- Có thể tăng `Q_tra` của A thêm 1 khi định danh hợp lệ.
- Vật phẩm B được ghi nhận ngoại lệ riêng để xử lý, không tùy tiện gán vào dòng B của đơn khác.
- Chỉ tiêu hoàn tiền không tự lấy số lượng trên nhãn kiện.

Đối với số serial, cần đối chiếu serial giao và nhận nếu chính sách yêu cầu. Đối với hàng không có serial, vẫn cần giới hạn theo dòng, lần giao và lượng quyền còn lại; không bắt buộc phải gán số thứ tự vật lý giả cho từng chiếc nếu hệ thống không cần.

## 10. Số lượng không tự biến thành số tiền

Cùng số lượng 1 chiếc có thể mang số tiền hoàn khác nhau tùy giá chốt, ưu đãi phân bổ, phần đã hoàn trước đó và chính sách áp dụng. Không dùng giá hiện tại trên danh mục để định giá hàng của một đơn lịch sử.

### 10.1. Ví dụ số tiền gắn với dòng 10 chiếc

Lấy đúng ảnh chụp **sau bước 8** ở mục 4, trước các bước hoàn tất ở mục 4.3. Giả định riêng cho bài tập tài chính:

- Giá trước giảm của dòng là `120.000 đồng/chiếc`.
- Giảm giá đã chốt là `60.000 đồng` cho 10 chiếc, phân bổ đều `6.000 đồng/chiếc`.
- Giá trị sau giảm của mỗi chiếc là `114.000 đồng`; tổng dòng là `1.140.000 đồng`.
- Không xét phí vận chuyển, thuế hoặc điểm thưởng; việc hủy/trả không thu hồi ưu đãi của phần còn lại theo chính sách mẫu.
- Toàn bộ `1.140.000 đồng` đã được thu. Đây là giả định để phân biệt hoàn tiền với giải tỏa tiền chưa thu.
- Mọi phần hủy trong ví dụ đều được hoàn đủ giá trị đã phân bổ. Chiếc nhận trả đã được kiểm tra và duyệt hoàn đủ. Không suy ra sự duyệt hoàn chỉ từ `Q_tra = 1`.

Khi đã hủy 4 chiếc và duyệt hoàn 1 chiếc trả:

| Phần hàng | Số lượng | Giá trị theo giả định |
|---|---:|---:|
| Hủy hoàn tất | 4 | `4 × 114.000 = 456.000 đồng` |
| Nhận trả và đã duyệt hoàn | 1 | `1 × 114.000 = 114.000 đồng` |
| Giao thành công chưa nhận trả | 3 | `3 × 114.000 = 342.000 đồng` |
| Còn giữ chỗ và đang giao | 2 | `2 × 114.000 = 228.000 đồng` |
| Tổng phân rã theo ví dụ | 10 | `1.140.000 đồng` |

Quyền hoàn theo ví dụ là `570.000 đồng`, nhưng **đã hoàn thực tế** còn phụ thuộc giao dịch hoàn thành công. Nếu các khoản hoàn đều thành công, số tiền thu ròng còn `570.000 đồng`, trong đó `228.000 đồng` vẫn gắn với phần nghĩa vụ chưa giao xong. Không gọi toàn bộ tiền thu ròng là doanh thu đã thực hiện chỉ vì phép tính số tiền đúng.

### 10.2. Các giới hạn cần phân tích

- Nếu tiền chỉ đang được ủy quyền giữ, hủy có thể làm giảm hoặc giải tỏa ủy quyền thay vì tạo giao dịch hoàn tiền.
- Với thanh toán khi nhận hàng, hủy phần chưa thu không tạo khoản hoàn bằng tiền đã thu.
- Nếu hoàn thiện quyền lợi bằng điểm, phiếu mua hoặc thay thế hàng, phải tách hình thức đó khỏi hoàn tiền mặt.
- Nếu khuyến mãi theo bậc số lượng hoặc ngưỡng giỏ, cần biết chính sách hủy/trả có giữ ưu đãi cũ hay tính lại. Không tự chọn tính lại theo chương trình đang chạy hôm nay.
- Nếu có phần dư làm tròn khi phân bổ tiền theo dòng hoặc theo chiếc, tổng phần hủy, trả và phần giữ lại phải khớp số tiền lịch sử. Không làm tròn độc lập đến mức hoàn vượt số đã thu của phần đó.

Số lượng dùng làm đầu vào xét quyền, còn sổ giao dịch tiền xác nhận việc thu, giải tỏa và hoàn đã thực hiện. Hai miền dữ liệu phải liên kết, không thay thế nhau.

## 11. Dữ liệu tối thiểu để giải thích được con số

Không nhất thiết lưu mọi chỉ tiêu như các ô có thể sửa thủ công. Có thể lưu trạng thái phần hàng và sự kiện rồi tạo bảng tổng hợp. Điều quan trọng là từ con số trên màn hình truy ra được căn cứ.

### 11.1. Các nhóm dữ liệu

| Nhóm | Dữ liệu cần có theo phạm vi bài |
|---|---|
| Dòng đặt | Mã dòng, SKU, đơn vị, số lượng, phiên bản, liên kết ảnh chụp giỏ và điều kiện giá |
| Xác nhận | Phần được chấp nhận, mốc xác nhận, định danh quyết định, phạm vi phần chưa quyết định |
| Phân bổ tồn | Mã giữ chỗ, dòng đơn, kho, số lượng, trạng thái hiệu lực, hạn, liên kết phần đã tiêu thụ |
| Thực hiện giao | Kiện hoặc lần giao, số lượng từng dòng, mốc bàn giao, kết quả giao, ngoại lệ |
| Hủy | Mã yêu cầu, số yêu cầu, số được chấp nhận, phần trước/sau xác nhận, lý do, mốc chốt |
| Trả | Mã yêu cầu trả, phần giao nguồn, số yêu cầu, số nhận thực, kết quả kiểm tra và trạng thái quyền |
| Liên kết tiền | Giá trị phân bổ lịch sử, quyết định hoàn, giao dịch hoàn, số tiền đã hoàn theo phần |
| Kiểm soát đồng bộ | Mã sự kiện, khóa chống trùng, phiên bản, thời điểm nghiệp vụ và thời điểm tiếp nhận |

### 11.2. Hợp đồng sự kiện phải nói rõ “phát sinh” hay “lũy kế”

Hai thông báo sau không được xử lý như nhau:

```text
A. Giao thành công thêm 2 chiếc cho dòng L01, lần giao G02.
B. Tổng đã giao thành công của dòng L01 tính đến phiên bản 9 là 2 chiếc.
```

Với A, đây là một biến động tăng nhưng phải loại trùng theo sự kiện và phần giao. Với B, đây là tổng trạng thái tại phiên bản được chỉ định, không cộng thêm 2 mỗi lần nhận lại.

Một hợp đồng minh họa cho biến động phát sinh:

```json
{
  "eventId": "EV-G02-DELIVERED-01",
  "eventType": "DELIVERY_SUCCEEDED",
  "orderId": "DH-2401",
  "orderLineId": "L01",
  "fulfillmentId": "G02",
  "quantityMode": "DELTA",
  "quantity": 2,
  "unit": "chiec",
  "sourceVersion": 3
}
```

Đây là hình thức minh họa, không phải chuẩn giao tiếp bắt buộc. Cần thêm khả năng truy vết mốc nghiệp vụ và mốc nhận dữ liệu trong thiết kế thực tế. Một `eventId` mới không tự chứng minh là giao mới nếu nhà cung cấp gửi lại cùng kết quả với mã khác; vẫn cần khóa nghiệp vụ ở cấp lần giao và phần số lượng.

### 11.3. Sự kiện đến sai thứ tự hoặc bị sửa

Nếu thông báo giao thành công đến trước bản ghi bàn giao do độ trễ tích hợp, không tạo thêm một lần giao hoặc tự hủy bản ghi vì “không có hàng đang đi”. Cần lưu ngoại lệ chờ ghép, truy vấn lại nguồn hoặc áp dụng cơ chế đối soát đã thống nhất. Không công bố các chỉ tiêu như thể đã hoàn toàn nhất quán khi còn phần chưa ghép.

Nếu nguồn sửa một thông báo giao nhầm, phải dùng loại điều chỉnh có tham chiếu và lý do. Không giả lập sửa lịch sử bằng “khách trả hàng” khi không có hàng trả, và không xóa mất dấu vết sự kiện cũ. Sau điều chỉnh, bảng tổng hợp cần phản ánh phiên bản hợp lệ nhưng vẫn giải thích được vì sao con số thay đổi.

## 12. Tiêu chí nghiệm thu theo từng dòng và từng phần số lượng

Các ca dưới đây là **độc lập**, trừ khi một ca tự nêu lịch sử trước đó. Các ví dụ giả định không cho vượt tồn và dùng mốc giao, trả như định nghĩa đầu bài. Mỗi ca phải kiểm tra cả con số lẫn hệ quả quyền lợi, không chỉ kiểm tra nhãn trạng thái đơn.

| # | Dữ kiện và hành động | Kết quả cần nghiệm thu |
|---:|---|---|
| 1 | Giỏ có 3 chiếc, chưa tạo đơn thành công | Không có dòng đơn với `Q_dat = 3` chỉ vì có giỏ |
| 2 | Đặt 10, hủy 2 trước xác nhận, xác nhận 8 | `Q_dat = 10`, `C0 = 2`, `Q_xn = 8`; không sửa đặt thành 8 |
| 3 | Xác nhận 5 nhưng mới phân bổ được 3 | `Q_xn = 5`, `R = 3`, `A = 2`; không báo 5 chiếc đã có giữ chỗ |
| 4 | Đang giữ 4, hết hạn 1 và cho tiếp tục chờ | `R` còn 3, `A` tăng 1; không tự tăng hủy |
| 5 | Đang giữ 4, tạo nhãn cho 4 nhưng chưa bàn giao | Nếu mốc tiêu thụ là bàn giao, `R` vẫn 4, `T` chưa tăng |
| 6 | Đang giữ 4, bàn giao 3 | `R` còn 1, `T` tăng 3, `D` chưa tăng |
| 7 | Có 3 đang giao, thành công 2 | `T` còn 1, `D` tăng 2; không coi cả dòng giao đủ |
| 8 | Cùng kết quả giao thành công 2 được gửi lại | `D` chỉ tăng một lần, không tiêu thụ thêm phần đang giao |
| 9 | Đã giao 3, kho nhận trả 1 | `D` vẫn 3, `Q_tra = 1`, giao chưa nhận trả là 2 |
| 10 | Đã giao 3, khách mới yêu cầu trả 2 | Số yêu cầu trả là 2 nhưng `Q_tra` vẫn 0 |
| 11 | Đã giao 3, hai yêu cầu trả đồng thời mỗi yêu cầu 2 | Không cấp tổng quyền cho 4 chiếc; xử lý phần tranh chấp rõ ràng |
| 12 | Xin trả 2 A, kho nhận 1 A và 1 hàng sai | `Q_tra` của A chỉ tăng 1; hàng sai có ngoại lệ riêng |
| 13 | Nhận trả 1 chiếc hỏng chưa có quyết định xử lý | Không tự tăng tồn bán được 1; không tự xác nhận tiền đã hoàn |
| 14 | Đang giữ 2, hủy thành công 1 trước bàn giao | `R` giảm 1, `C1` tăng 1; chỉ phân bổ của phần hủy được giải phóng |
| 15 | Xin hủy 2 nhưng chỉ chấp nhận 1 | Số yêu cầu hủy là 2, số hủy hoàn tất chỉ tăng 1; giải thích phần không chấp nhận |
| 16 | Hủy 1 và bàn giao 2 cạnh tranh trên phần giữ 2 | Không có kết quả cuối `C1 = 1` cùng `T = 2` cho cùng phạm vi |
| 17 | Hai đơn cùng giữ chiếc tồn cuối | Tổng giữ hiệu lực tối đa 1; bên không có giữ được đưa vào kết quả nghiệp vụ hợp lệ |
| 18 | Yêu cầu đặt 2 được gửi lại với cùng khóa và cùng dữ kiện | Một đơn, một `Q_dat = 2`, không giữ hay thu tiền lặp |
| 19 | Cùng khóa đặt nhưng lần sau đổi 2 thành 3 | Không âm thầm cộng thêm hoặc ghi đè; trả xung đột/luồng yêu cầu mới |
| 20 | Kiện đầu chỉ chứa 2/3 chiếc dòng A và không chứa B | Chỉ tăng giao A thêm 2; B không tăng; không đánh dấu toàn đơn giao đủ |
| 21 | Giao thất bại rồi hoàn về, chưa từng giao thành công | Không tăng `Q_giao` hoặc `Q_tra` sau bán; dùng kết cục thất bại/hủy đã định nghĩa |
| 22 | Phần đã hủy chưa từng thu tiền | Không tạo hoàn tiền như đã thu; nếu có ủy quyền thì xử lý giải tỏa phù hợp |
| 23 | Đã nhận trả 1, quyết định hoàn 114.000 đồng nhưng giao dịch hoàn thất bại | Quyền hoàn và tiền đã hoàn tách biệt; không báo khách đã nhận hoàn thành công |
| 24 | Bảng đơn và kho được lấy ở hai phiên bản khác nhau | Phát hiện lệch mốc, chờ đồng bộ/đối soát; không kết luận sai từ tổng tạm thời |

Có thể bổ sung ca sửa đơn, hàng cân ký, bộ sản phẩm hoặc đổi hàng nếu doanh nghiệp có nghiệp vụ tương ứng. Không tự mang kết quả của ca này sang làm số dư đầu của ca khác.

## Lỗi thường gặp và cách sửa

1. **Dùng một cột `quantity` cho mọi giai đoạn.** Không biết 5 là khách đặt, kho giữ hay khách nhận. Cần nhãn nghiệp vụ và mốc đo rõ ràng.
2. **Giảm lượng đặt khi hủy.** Báo cáo không còn giải thích được nhu cầu ban đầu và tỷ lệ hủy. Giữ lịch sử hoặc phiên bản điều chỉnh riêng.
3. **Cho xác nhận bằng giữ chỗ.** Mất phần cam kết chờ hàng hoặc hứa sai khả năng có tồn. Phải thống nhất mốc xác nhận với chính sách bán.
4. **Cộng mọi bản ghi giữ chỗ từng tạo.** Phân bổ đã hết hạn hoặc đã tiêu thụ làm phình tồn chiếm dụng. Chỉ cộng hiệu lực và kiểm soát liên kết thay thế.
5. **Xem xuất kho là giao thành công.** Khách chưa nhận đã bị coi hết nghĩa vụ giao. Tách bàn giao vận chuyển với kết quả giao.
6. **Trừ trả khỏi giao lũy kế.** Mất lịch sử đã giao và làm sai tỷ lệ trả. Giữ cả giao lũy kế và trả lũy kế.
7. **Gọi hàng giao thất bại hoàn về là trả sau bán.** Làm sai căn cứ quyền trả và thống kê chất lượng. Tách loại luồng quay về.
8. **Lấy số yêu cầu hủy làm số đã hủy.** Giải phóng tồn hoặc hoàn tiền trước khi biết phần được chấp nhận. Chỉ chốt theo quyết định cuối phù hợp.
9. **Kiểm tra hủy và giao riêng lẻ.** Hai luồng đều hợp lệ ở thời điểm đọc nhưng cùng tiêu thụ một phần hàng. Phải bảo vệ kết quả cạnh tranh.
10. **Chống trùng chỉ ở bước tạo đơn.** Giao và nhận trả gửi lại vẫn có thể bị cộng hai lần. Mỗi biến động quan trọng cần nhận diện trùng theo nghiệp vụ.
11. **Dùng số lượng trả để hoàn theo giá hiện tại.** Giá sau mua có thể đã đổi, làm hoàn thừa hoặc thiếu so với giá trị khách thực trả cho phần hàng. Dùng phần tiền lịch sử và chính sách của đơn.
12. **Tự nhập lại tồn bán được khi nhận trả.** Hàng lỗi hoặc chờ kiểm tra bị bán tiếp. Tách nhận hàng với quyết định chất lượng và xử lý tồn.
13. **Cộng số lượng khác đơn vị ở cấp đơn.** Tổng “5 sản phẩm” có thể trộn hộp, chiếc và kg. Chỉ cộng khi cùng đơn vị/ngữ nghĩa hoặc dùng chỉ tiêu số dòng rõ tên.
14. **Đặt một nhãn trạng thái cho cả dòng có nhiều phần khác nhau.** “Đang giao” có thể che phần đã hủy và đang trả. Giữ các số lượng phần, nhãn tổng hợp chỉ phục vụ đọc nhanh.

## Bài thực hành

Bốn bài dưới đây là **bốn tình huống độc lập**, đi từ đọc số lượng, tìm sai lệch đến tranh chấp thao tác và thiết kế tổng hợp. Chỉ dùng dữ kiện trong từng bài, không lấy số dư từ ví dụ hoặc bài khác. Phần đối chiếu được đặt riêng để người học tự tính trước.

### Bài 1. Đọc một dòng có nhiều phần

Một dòng đặt 12 chiếc. Khách hủy 3 chiếc trước xác nhận; bên bán xác nhận 9 chiếc còn lại. Kho giữ 8 chiếc, sau đó bàn giao vận chuyển 5 chiếc. Trong 5 chiếc đang giao, khách đã nhận thành công 4. Tiếp theo, bên bán chấp nhận hủy 1 chiếc đang chờ tồn và 1 chiếc đang giữ. Cuối cùng, kho nhận khách trả lại 2 chiếc thuộc phần đã giao; chưa có thông tin duyệt hoàn tiền.

Hãy xác định:

1. Sáu số đặt, xác nhận, giữ chỗ, giao, hủy và trả.
2. Số đang giao và phần cam kết chưa giao.
3. Phương trình đối soát số lượng.
4. Có đủ dữ kiện kết luận đã hoàn tiền cho 2 chiếc hay không?

<details>
<summary>Đối chiếu bài 1</summary>

**1. Sáu chỉ tiêu và diễn biến:**

Sau xác nhận: `A = 9`. Giữ 8: `A = 1`, `R = 8`. Bàn giao 5: `R = 3`, `T = 5`. Giao thành công 4: `T = 1`, `D = 4`. Hủy 1 ở `A` và 1 ở `R`: `A = 0`, `R = 2`, `C1 = 2`. Trước đó `C0 = 3`.

Sáu số là: đặt 12, xác nhận 9, giữ chỗ 2, giao 4, hủy 5, nhận trả 2.

**2. Đang giao và cam kết còn mở:**

Đang giao 1; cam kết chưa giao là `A + R + T = 0 + 2 + 1 = 3`.

**3. Phương trình đối soát:**

```text
Q_dat = U + A + R + T + D + C0 + C1
12    = 0 + 0 + 2 + 1 + 4 + 3 + 2
Q_xn  = A + R + T + D + C1
9     = 0 + 2 + 1 + 4 + 2
```

**4. Kết luận về hoàn tiền:**

Giao chưa nhận trả là `4 − 2 = 2`. Nhận trả không giảm `D`. Chưa đủ dữ kiện về quyền hoàn, giá trị được duyệt hay giao dịch hoàn; không kết luận đã hoàn tiền.

</details>

### Bài 2. Tìm lỗi bản tổng hợp

Dòng đặt 6 chiếc, tất cả đã xác nhận. Nhật ký hợp lệ cho biết giữ 6, bàn giao 4, giao thành công 3, hủy 1 trong 2 chiếc còn giữ, nhận trả 1 trong 3 chiếc đã giao. Không có hành động nào khác.

Bảng tổng hợp lại hiển thị:

```text
Đặt: 5
Xác nhận: 6
Giữ chỗ: 2
Đang giao: 1
Giao thành công: 2
Hủy: 1
Nhận trả: 1
```

Hãy trả lời ba yêu cầu:

1. Chỉ ra các số sai và nêu các số đúng.
2. Giải thích nguyên nhân có thể dẫn đến từng sai lệch.
3. Nêu cách kiểm tra và khắc phục mà không xóa lịch sử.

<details>
<summary>Đối chiếu bài 2</summary>

**1. Các số đúng:**

Các số đúng phải là đặt 6, xác nhận 6, giữ chỗ 1, đang giao 1, giao thành công lũy kế 3, hủy 1, nhận trả 1.

**2. Nguyên nhân cần kiểm chứng:**

- Đặt bị giảm xuống 5, có thể do đã lấy số sau hủy ghi đè lượng ban đầu.
- Giữ chỗ vẫn 2, có thể chưa trừ phần hủy hoặc chưa xử lý giải phóng đúng phân bổ.
- Giao bị giảm xuống 2, có thể đã trừ trả vào chỉ tiêu giao lũy kế.

**3. Kiểm tra và khắc phục:**

Tổng đúng: `1 + 1 + 3 + 1 = 6` với các ngăn giữ, đang giao, đã giao, hủy; không cộng trả thêm vào tổng. Cần đối chiếu quyết định hủy, hiệu lực phân bổ, lần giao nguồn của trả và phiên bản bảng tổng hợp. Nếu chỉ là độ trễ, xử lý đồng bộ; nếu là ánh xạ sai, sửa cách lập tổng có truy vết. Không xóa sự kiện giao hoặc tạo một đơn đặt bổ sung để ép số khớp.

</details>

### Bài 3. Một yêu cầu hủy cạnh tranh và quyền hoàn

Dòng đặt 3 chiếc, đã xác nhận và đang giữ đủ 3. Giá trị sau phân bổ giảm giá là 90.000 đồng/chiếc; không có phí hoặc điều chỉnh khác. Toàn bộ 270.000 đồng đã được thu.

Kho muốn bàn giao cả 3 chiếc. Cùng lúc, khách yêu cầu hủy 1 chiếc. Chính sách mẫu: chỉ hủy trực tiếp trước bàn giao; phần hủy hợp lệ được hoàn đủ giá trị đã phân bổ. Sau đó có một thông báo giao thành công bị gửi lặp hai lần cho cùng một phần hàng.

1. Nêu hai kết cục hợp lệ tùy thao tác thắng, không trộn hai nhánh.
2. Trong nhánh hủy thắng, nếu 2 chiếc còn lại giao thành công, các chỉ tiêu chính và quyền hoàn hủy là bao nhiêu?
3. Thông báo giao thành công lặp có làm tăng số giao thêm lần nữa không?

<details>
<summary>Đối chiếu bài 3</summary>

**1. Hai kết cục hợp lệ:**

**Nhánh hủy thắng:** hủy 1 trước bàn giao. `C1 = 1`, `R` còn 2; kho chỉ bàn giao 2, sau đó nếu giao đủ thì `D = 2`, `T = 0`, `R = 0`. `Q_dat = 3`, `Q_xn = 3`, `Q_huy = 1`, `Q_tra = 0`. Quyền hoàn của phần hủy là 90.000 đồng theo giả định. Chỉ ghi đã hoàn khi giao dịch hoàn thành công.

**Nhánh bàn giao thắng:** `T = 3`, `R = 0`, `C1 = 0` ở thời điểm chốt. Yêu cầu hủy không được coi là hủy trực tiếp đã hoàn tất; xử lý theo luồng hàng đang giao. Không mang khoản hoàn 90.000 đồng của nhánh kia sang nhánh này như một kết quả tự động.

**2. Chốt nhánh hủy thắng sau giao đủ:** Đặt 3, xác nhận 3, giữ 0, giao 2, hủy 1, trả 0; quyền hoàn 90.000 đồng, độc lập với kết quả giao dịch hoàn. Hai phần được giao và một phần hủy khớp ba chiếc ban đầu.

**3. Xử lý thông báo giao lặp:**

Thông báo giao lặp cho cùng phần hàng chỉ ghi nhận thành công một lần. Trong nhánh hủy thắng, sau hai lần nhận cùng thông báo giao 2 chiếc, `D` vẫn bằng 2, không thành 4. Giá trị phần chưa hủy là 180.000 đồng, không phải căn cứ để thu lại lần hai.

</details>

### Bài 4. Chiếc cuối, nhận trả lặp và khoản hoàn chưa xong

Hai khách tạo hai đơn độc lập `OA/LA` và `OB/LB`, cùng SKU `TUI-XAM`, mỗi dòng 1 chiếc; đơn vị chiếc. Tồn có thể phân bổ ban đầu là 1; không cho vượt tồn, nhưng cho xác nhận trước và chờ tồn. Mỗi dòng có giá gốc 150.000 đồng, ưu đãi đã chốt 30.000 đồng, giá trị thực trả 120.000 đồng. Mỗi đơn đã thu đủ 120.000 đồng; không có phí, thuế hay điều chỉnh khác; hủy và trả không thu hồi ưu đãi.

Hai dòng đều được xác nhận. `OA` giữ chỗ thắng, `OB` chờ tồn. Khách A gửi lại đúng yêu cầu đặt với cùng khóa và cùng dữ kiện. Sau đó khách B hủy phần chờ tồn, hủy được chấp nhận; quyền hoàn 120.000 đồng đã duyệt nhưng giao dịch hoàn của B thất bại và chưa có lần hoàn thành công nào.

Chiếc của A được bàn giao và giao thành công. Khách A mở yêu cầu trả 1 chiếc, được duyệt giữ quyền cho đúng phần đã giao, rồi kho nhận đúng chiếc đó. Kết quả nhận được gửi hai lần với hai mã thông báo khác nhau nhưng cùng phiếu nhận và phần hàng nguồn. Kiểm tra cho biết hàng lỗi; chính sách mẫu vẫn hoàn đủ nhưng phải cách ly, không bán lại. Giao dịch hoàn cho A đã thành công 120.000 đồng. Không còn hành động nào khác; ảnh chụp cuối đã ghép đủ các nguồn.

Yêu cầu đầu ra:

1. Lập bảng sáu chỉ tiêu chính, `U,A,T` và phương trình bảo toàn riêng cho từng dòng.
2. Chỉ rõ phạm vi chống trùng ở bước tạo đơn và nhận trả; giải thích vì sao không gộp hai đơn dù cùng SKU.
3. Nêu ràng buộc chiếc tồn cuối và ảnh hưởng của hủy B, nhận trả A lên quyền giữ chỗ/tồn bán được.
4. Lập bảng quyền hoàn đã duyệt, tiền đã hoàn thành công, tiền còn phải hoàn của A và B; tính tổng tiền thu ròng nhưng không gọi đó là doanh thu.
5. Viết ít nhất năm tiêu chí Given–When–Then cho: tranh chiếc cuối, gửi lại đặt hàng, gửi lại nhận trả, hàng lỗi cách ly và giao dịch hoàn thất bại.

<details>
<summary>Đối chiếu bài 4</summary>

**1. Ảnh chụp từng dòng:**

| Dòng | Đặt | Xác nhận | Giữ chỗ | Giao lũy kế | Hủy | Nhận trả | `U` | `A` | `T` |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| `OA/LA` | 1 | 1 | 0 | 1 | 0 | 1 | 0 | 0 | 0 |
| `OB/LB` | 1 | 1 | 0 | 0 | 1 | 0 | 0 | 0 | 0 |

A: `1 = 0+0+0+0+1+0+0`. B: `1 = 0+0+0+0+0+0+1`. Thứ tự là `U,A,R,T,D,C0,C1`; B hủy sau xác nhận nên thuộc `C1`, không phải `C0`. Nhận trả của A là lớp trên `D=1`, không làm tổng thành 2 và không đưa `D` về 0.

**2. Chống trùng đúng phạm vi:** Yêu cầu tạo `OA` gửi lại trả cùng đơn, không tạo dòng, giữ chỗ hoặc thu tiền thêm. Nhận trả được nhận diện theo hành động nhận, phiếu nhận, dòng và phần giao nguồn; hai mã thông báo không tạo hai lần nhận. `OA` và `OB` là hai ý định mua độc lập, không được loại B như một bản gửi lại chỉ vì trùng SKU/số lượng. Các khóa phải phân biệt loại hành động và phạm vi nguồn, không dùng chung một khóa cho đặt và trả.

**3. Tồn và quyền:** Khi tranh chiếc cuối, `R_A + R_B <= 1`; A có `R=1`, B có `A=1,R=0`. Hủy B chuyển `A_B` sang `C1_B`, không có giữ chỗ của B để giải phóng và không được chạm vào phân bổ của A. Khi A bàn giao, giữ chỗ của A được tiêu thụ. Nhận hàng lỗi của A không tăng tồn bán được; một chiếc được cách ly và quyền trả chỉ tiêu thụ một lần. Không lấy phần hủy B hoặc nhận trả A để tuyên bố kho có một chiếc bán được nếu chưa có quyết định tồn phù hợp.

**4. Đối soát tiền:**

| Đơn | Quyền hoàn đã duyệt | Đã hoàn thành công | Còn phải hoàn |
|---|---:|---:|---:|
| A | 120.000 đồng | 120.000 đồng | 0 đồng |
| B | 120.000 đồng | 0 đồng | 120.000 đồng |
| Tổng | 240.000 đồng | 120.000 đồng | 120.000 đồng |

Tổng đã thu 240.000 đồng, thu ròng hiện tại `240.000 − 120.000 = 120.000 đồng`. Toàn bộ phần thu ròng này còn gắn với nghĩa vụ hoàn B; giao dịch thất bại không làm mất quyền đã duyệt. Không dùng giá gốc 150.000 đồng hay số lần nhận thông báo để tính tiền hoàn.

**5. Năm tiêu chí nghiệm thu gợi ý:**

| # | Given | When | Then |
|---:|---|---|---|
| 1 | Tồn có thể phân bổ 1, hai dòng đều xin giữ 1, A thắng | Chốt hai kết quả phân bổ | A giữ 1, B giữ 0 và chờ tồn 1; tổng giữ không vượt 1 |
| 2 | Yêu cầu tạo A đã thành công | Gửi lại cùng khóa, cùng dữ kiện | Trả cùng đơn A, đặt vẫn 1; không thu hoặc giữ thêm |
| 3 | Phiếu nhận trả A đã được ghi nhận | Nhận thông báo mới mã nhưng cùng phiếu và phần giao nguồn | Nhận trả vẫn 1, giao vẫn 1; không cấp thêm quyền hoàn |
| 4 | Nhận đúng chiếc A nhưng kiểm tra thấy lỗi, chính sách hoàn đủ | Duyệt hoàn và xử lý tồn | Quyền hoàn 120.000 đồng; cách ly 1, tồn bán được không tăng |
| 5 | Hủy B hoàn tất, quyền hoàn đã duyệt 120.000 đồng | Giao dịch hoàn thất bại | Hủy vẫn 1; đã hoàn thành công vẫn 0; còn khoản phải hoàn 120.000 đồng để xử lý tiếp |

Mỗi hàng kiểm tra một kết quả có thể đối chiếu; không chỉ xác nhận màn hình hiển thị “thành công”.

</details>

## Câu hỏi tự kiểm tra

1. Trước khi cộng hoặc đối soát hai số lượng lấy từ hai màn hình, phải kiểm tra những thuộc tính nào?
2. Vì sao nhận trả không làm giảm giao thành công lũy kế trong mô hình này?
3. Khi nào xác nhận lớn hơn giữ chỗ vẫn là kết quả hợp lệ, và khi nào thông điệp xác nhận có thể làm khách hiểu sai?
4. Vì sao nhãn “đang giao” của cả đơn không đủ để quyết định số còn được hủy?
5. Giữ chỗ hết hạn có nhất thiết làm lượng hủy tăng không? Nghĩa vụ được chuyển về đâu trong luồng cho chờ?
6. Một mã thông báo mới có luôn chứng minh một lần giao hoặc nhận trả mới không?
7. Hàng chưa giao thành công được hãng vận chuyển hoàn về có được đưa vào `Q_tra` sau bán không? Vì sao?
8. Có quyết định hoàn hoặc bản ghi hoàn tiền đã đủ để kết luận khách được hoàn thành công chưa?

<details>
<summary>Đáp án gợi ý cho 8 câu hỏi tự kiểm tra</summary>

1. Kiểm tra mã đơn/dòng, SKU/biến thể, đơn vị, phiên bản phạm vi đặt, thời điểm chốt và ngữ nghĩa/mốc đo. Hai số cùng tên nhưng khác mốc hoặc một số là lũy kế, một số là tức thời không thể cộng như hai tập loại trừ.
2. Một chiếc được trả vẫn đã từng giao thành công; `Q_tra` theo dõi lớp hàng quay về thuộc `D`. Muốn biết số giao chưa nhận trả dùng `D−Q_tra`, không ghi đè lịch sử giao.
3. Hợp lệ khi đã chấp nhận chờ tồn: phần chênh có thể nằm ở `A`, `T`, `D` hoặc `C1` theo phương trình xác nhận. Nếu giao diện hứa “đã có hàng chắc chắn” mà chưa có bảo đảm tồn tương ứng, dữ liệu có thể khớp nhưng lời hứa với khách vẫn sai.
4. Đơn có thể đồng thời có phần giữ chỗ, đang đi, đã giao và hủy. Quyền hủy cần mốc chặn và lượng còn hợp lệ của từng phần dòng, không dựa vào một nhãn tổng hợp che mất khác biệt đó.
5. Không. Trong luồng cho tiếp tục chờ, `R` giảm và `A` tăng cùng lượng; tổng nghĩa vụ không đổi. Chỉ khi có quyết định hủy cuối cùng theo chính sách mới chuyển lượng sang `C1`.
6. Không. Nhà cung cấp có thể phát thông báo mới cho cùng kết quả nguồn; phải đối chiếu khóa nghiệp vụ của lần giao/phiếu nhận và phần hàng. Nếu chỉ dựa vào mã thông báo, các chỉ tiêu lũy kế và quyền lợi có thể bị nhân đôi.
7. Không theo định nghĩa của bài: chưa có lần giao thành công làm căn cứ trả sau mua. Ghi vào luồng hoàn về do giao thất bại; nếu kết cục được tách thành `F` thì phải mở rộng phương trình, không đồng thời tính vào `C1` và `F`.
8. Chưa. Quyết định cho biết số phải hoàn; bản ghi xử lý có thể còn chờ hoặc thất bại. Chỉ tiêu đã hoàn thành công phải dựa trên kết quả giao dịch tiền, đồng thời còn liên kết với phần hàng để tránh trả tiền lặp.

</details>

## Checklist nghiệm thu

- [ ] Mỗi chỉ tiêu có tên, đơn vị, mốc đo, tính chất tức thời/lũy kế và phạm vi dòng xác định được.
- [ ] Dữ liệu đối soát dùng cùng phiên bản và thời điểm chốt; phần tích hợp chưa ghép được hiển thị thành ngoại lệ.
- [ ] Tổng `U+A+R+T+D+C0+C1` khớp `Q_dat`; nếu có kết cục khác đã bổ sung ngăn và công thức tương ứng.
- [ ] `Q_xn=A+R+T+D+C1` khớp mô hình; hủy sau xác nhận không làm mất lịch sử xác nhận.
- [ ] Nhận trả không giảm `D`, không vượt phần giao có căn cứ và không bị cộng vào tổng các ngăn loại trừ.
- [ ] Kiểm thử hai dòng tranh chiếc tồn cuối không làm tổng giữ hiệu lực vượt lượng có thể phân bổ khi cấm bán vượt tồn.
- [ ] Gửi lại yêu cầu đặt, bàn giao, giao và nhận trả không tạo thêm nghĩa vụ; đổi dữ kiện với cùng khóa được xử lý xung đột rõ ràng.
- [ ] Hủy cạnh tranh bàn giao có kết quả cuối duy nhất cho cùng phần hàng; không vừa giải phóng vừa giao phần đó.
- [ ] Kiện giao một phần được ánh xạ đúng số lượng từng dòng; giao thất bại hoàn về không bị tính là trả sau bán.
- [ ] Hai yêu cầu trả đồng thời không dùng trùng quyền; hàng sai hoặc hàng lỗi có kết quả kiểm tra và xử lý tồn riêng.
- [ ] Giá trị hoàn bám phân bổ lịch sử, tổng hoàn không vượt quyền hợp lệ, giao dịch thất bại còn hiển thị khoản phải xử lý.
- [ ] Ảnh chụp cuối giải thích được phần còn giao, quyền trả còn giữ, hàng cách ly và khoản hoàn còn mở; không đóng toàn đơn chỉ theo nhãn tổng hợp.

## Ghi nhớ để đọc đúng một dòng đơn

Trước khi sử dụng bất kỳ cột số lượng nào, hãy trả lời bốn câu hỏi: **của dòng nào, đo ở mốc nào, là số hiện tại hay lũy kế, và có chồng lên số nào khác không?**

Đặt là yêu cầu đã tiếp nhận; xác nhận là phạm vi đã chấp nhận; giữ chỗ là phân bổ còn hiệu lực; giao là kết quả thành công theo mốc đã chọn; hủy là nghĩa vụ chưa giao đã chấm dứt; trả là luồng quay về gắn với phần đã giao. Không cộng sáu số đó thành tổng đơn, không dùng một số để thay thế cả tồn kho lẫn tiền.

Khi đối soát được từng phần và bảo vệ được các chuyển đổi cạnh tranh, hệ thống mới có thể trả lời chính xác khách còn được nhận gì, kho còn đang giữ gì và phần quyền lợi nào cần tiếp tục xử lý.

## Tài liệu tham khảo

Các nguồn chính thức dưới đây dùng để đối chiếu cách một nền tảng tách dữ liệu và trạng thái, không biến mô hình giảng giải của bài thành chuẩn bắt buộc của Shopify. Đặc biệt, phải đọc định nghĩa từng trường trước khi ánh xạ; không tự xem “fulfilled” là đã giao thành công cho khách hoặc “return quantity” là đã nhận vật lý. Các URL đã được kiểm tra truy cập khi biên soạn.

1. [Shopify GraphQL Admin API 2026-01 — LineItem](https://shopify.dev/docs/api/admin-graphql/2026-01/objects/LineItem): Tra cứu số lượng dòng và phân bổ giảm giá, nhất là sự khác nhau giữa `quantity` và `currentQuantity`; không lấy trường số lượng sau hoàn/xóa thay cho lịch sử đặt gốc của bài.
2. [Shopify Help Center — How inventory states work](https://help.shopify.com/en/manual/inventory-and-locations/fundamentals/inventory-states): Đối chiếu tồn vật lý, có thể bán, đã cam kết và không thể bán; dùng để phân biệt nhận lại hàng với khả năng đưa hàng vào bán tiếp.
3. [Shopify GraphQL Admin API 2026-01 — Return](https://shopify.dev/docs/api/admin-graphql/2026-01/objects/Return): Tra cứu yêu cầu trả, trạng thái, các dòng trả và liên kết vận chuyển ngược; sự tồn tại của một yêu cầu trả không tự chứng minh kho đã nhận hàng.
4. [Shopify GraphQL Admin API 2026-01 — Refund](https://shopify.dev/docs/api/admin-graphql/2026-01/objects/Refund): Tra cứu quan hệ giữa hồ sơ hoàn và giao dịch tiền; dùng để kiểm tra vì sao có bản ghi hoàn chưa đủ chứng minh tiền đã hoàn thành công.
