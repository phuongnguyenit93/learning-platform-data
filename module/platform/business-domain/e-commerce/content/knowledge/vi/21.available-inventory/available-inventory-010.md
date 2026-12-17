# Thực hành tính tồn khả dụng cho cùng mã hàng ở hai kho

> **Trọng tâm bài học:** Tính và đối chiếu lượng có thể nhận đơn của cùng một biến thể ở hai kho qua giữ chỗ, xuất từng phần, hủy và nhận trả khác kho. **Nguyên tắc cốt lõi:** Tách vật lý, chất lượng và quyền theo đúng nguồn; chỉ cộng các phần không trùng, không để một lần gửi lại tạo thêm hàng hoặc tiền.

## Mục tiêu học tập

- Tính khả dụng từng kho từ số vật lý gộp, phần không được bán, quyền giữ và dự phòng đã xác định rõ.
- Kiểm chứng phương án chia một dòng cho hai kho mà không cấp quá nguồn hoặc trừ cả quyền cha lẫn quyền con.
- Lập bảng diễn tiến số lượng khi xuất từng phần, hủy phần chưa xuất và nhận trả tại kho khác kho giao.
- Đối chiếu bảo toàn vật lý, quyền đã dùng và tiền hoàn từ phân bổ giá gốc của từng đơn vị.
- Viết tiêu chí nghiệm thu cho nguồn chồng lấn, ảnh chụp lệch kỳ, cạnh tranh và thông báo lặp.

## 1. Đích thực hành: một mã hàng, hai kho, nhiều lớp quyền

Một cửa hàng còn 18 áo tại kho A và 14 áo tại kho B. Cộng hai số được 32 chiếc không có nghĩa cửa hàng được nhận thêm đơn 32 chiếc. Một phần hàng đang cách ly hoặc hỏng; một phần đã bảo vệ các lần mua trước; một phần bị giữ tạm; và nhà bán có thể chừa một mức dự phòng. Ngay cả khi còn đủ tổng lượng, khách yêu cầu giao một kiện vẫn có thể không được đáp ứng từ một kho duy nhất.

Bài này yêu cầu người học dựng được **bảng tính có thể truy ngược**, thay vì chỉ đưa ra một số tồn cuối. Với cùng một mã hàng, cần giải thích đồng thời:

- Tại một thời điểm, mỗi kho còn bao nhiêu hàng vật lý, hàng không được bán, quyền giữ và lượng có thể nhận đơn mới?
- Khi chia một đơn cho hai kho, những chiếc nào đã bị trừ khỏi quyền bán và trừ ở đâu?
- Khi xuất từng phần, hủy phần chưa xuất, nhận hàng trả tại kho khác, các lớp số lượng thay đổi thế nào?
- Gửi lại yêu cầu hoặc nhận thông báo trùng có làm tăng giữ chỗ, tăng xuất hàng hay tăng tồn không?
- Vì sao tiền hoàn dựa trên giá trị đã chốt của từng đơn vị, không suy từ số tồn vừa tăng?

Các tên kho, mã hàng, số tiền và chính sách trong bài là dữ kiện giả định để luyện phân tích nghiệp vụ. Chúng không đại diện cho quy tắc mặc định của một phần mềm quản lý kho.

Phạm vi chính là **tồn hiện có có thể dùng cho bán ngay** của một biến thể áo tại hai kho. Hàng dự kiến về và hàng đang điều chuyển được xem riêng, chưa tự nhập vào lượng bán ngay. Các dòng sản phẩm khác không được dùng để bù số lượng chỉ vì cùng tên thương mại.

## 2. Chốt hợp đồng số liệu trước khi cầm máy tính

### 2.1. Hạt dữ liệu phải đủ hẹp

Đối tượng cần tính trong ca chính là mã `AO-BL-M`: áo màu xanh, cỡ M, đơn vị chiếc. Hai kho vật lý là `KHO-A` và `KHO-B`. Chỉ hàng đã hiện diện và thuộc quyền sử dụng của nhà bán tại từng kho mới tham gia cột vật lý của ca.

Không dùng tổng của “Áo xanh” nếu số đó gộp cỡ S, M và L. Không cộng thêm “Kho online A” nếu đó chỉ là tên kênh hoặc góc nhìn của chính `KHO-A`. Hai tên kho trên giao diện không chứng minh có hai bể hàng độc lập.

Một hàng tính toán tối thiểu cần được hiểu là:

```text
mã biến thể + đơn vị tính + kho vật lý + phạm vi quyền sở hữu
+ thời điểm chốt + nguồn dữ liệu + quy ước các cột
```

Nếu có quản lý lô, hạn dùng hoặc chất lượng chi tiết, số khả dụng ở kho phải được tổng hợp từ những phần nguồn đủ điều kiện. Với bài này, mọi áo đạt chất lượng trong cùng kho được phép thay thế cho nhau và không có hạn dùng.

### 2.2. Các cột dùng trong bài

| Ký hiệu | Ý nghĩa trong bài | Điều phải xác nhận khi đọc dữ liệu thực tế |
| :--- | :--- | :--- |
| `P` | Hàng vật lý đang ở kho, gồm cả phần chưa được bán | Đây là số gộp, chưa trừ giữ chỗ và chưa trừ chất lượng |
| `U` | Phần vật lý không được bán: cách ly, hỏng hoặc bị chặn theo chính sách | Các nhóm con không chồng lên nhau |
| `E` | Hàng hiện có đủ điều kiện chất lượng, `E = P − U` | Chưa trừ những quyền giữ đang hiệu lực |
| `F` | Quyền giữ cho các đơn đã được chấp nhận, chưa xuất | Không gồm hàng đã xuất; không trùng giữ tạm |
| `T` | Quyền giữ tạm cho các lần xác nhận chưa chấp nhận | Có nguồn, lượng và trạng thái hiệu lực rõ |
| `S` | Mức dự phòng không mở cho đơn mới trong ca | Là phần chính sách bổ sung, chưa nằm trong `U`, `F`, `T` |
| `R` | Tổng lượng giữ hiệu lực, `R = F + T` | Chỉ cộng các phần không trùng và còn hiệu lực |
| `N` | Số dư tính được trước khi chặn về 0, `N = E − R − S` | Giữ số âm để phát hiện thiếu nguồn bảo vệ |
| `A` | Lượng công bố có thể nhận thêm từ kho, `A = max(0, N)` | Còn phải thỏa chính sách cấp phát, không phải lời hứa vô điều kiện |

Giữ chỗ không phải là một nhóm chất lượng. Một chiếc hàng tốt đang giữ cho đơn cũ vẫn nằm trong `E`, sau đó bị trừ bằng `R`. Nếu nguồn gửi sẵn số “có thể bán” đã ròng giữ chỗ mà tiếp tục trừ `R`, kết quả sẽ thấp sai. Bài này chỉ dùng nguồn gộp theo định nghĩa trong bảng.

### 2.3. Những thứ không được âm thầm cộng hoặc trừ thêm

- Hàng dự kiến nhận nhưng chưa có xác nhận thực nhận không nằm trong `P`. Hàng đã thực nhận mà còn chờ kiểm tra được ghi vào `P` đồng thời vào `U`, chưa tăng khả dụng.
- Hàng đã xuất khỏi kho không tiếp tục nằm trong `P` chỉ vì chưa đối soát phí giao hoặc COD.
- Tiền đã thu không tự làm tăng hoặc giảm số lượng vật lý; tác động tồn đi qua quyền giữ và chứng từ hàng.
- Một quyền giữ cấp đơn đã chia xuống hai kho chỉ bị tính một lần theo các phần con. Không trừ cả lượng cha lẫn lượng con.
- Dự phòng `S` không được trừ thêm nếu nhà bán đã mô hình nó thành một phần lượng không được bán trong `U`.
- Lượng trả được duyệt không phải lượng đã nhận lại. Lượng đã nhận lại chưa chắc là lượng đạt điều kiện bán.

Trước mỗi phép cộng, người phân tích nên hỏi: **Hai con số này mô tả hai phần hàng độc lập, hay hai góc nhìn của cùng một phần hàng?**

Sơ đồ dưới đây là luồng kiểm chứng nghiệp vụ của bản tính, không quy định một cách khóa dữ liệu hay công nghệ triển khai. Nhánh không đủ căn cứ không được đi thẳng tới cam kết bán.

```mermaid
flowchart TD
    A["Nhận ảnh chụp nguồn tại từng kho"] --> B{"Đúng biến thể, đơn vị và cùng mốc?"}
    B -- "Không" --> C["Giữ kết quả chưa xác định và xác minh nguồn"]
    B -- "Có" --> D["Tách vật lý, chất lượng, giữ hiệu lực và dự phòng"]
    D --> E["Tính số dư từng kho và giữ cảnh báo âm"]
    E --> F{"Có phương án đủ từng kho và đúng chính sách tách?"}
    F -- "Không" --> G["Không hứa đủ; đề nghị phương án khác để xác nhận"]
    F -- "Có" --> H["Kiểm tra tại điểm chốt và ghi quyền cha cùng các phần kho"]
    H --> I["Nhận nghiệp vụ xuất, hủy, nhận trả hoặc kiểm tra"]
    I --> J{"Đúng nguồn, phạm vi và chưa áp dụng?"}
    J -- "Lặp" --> K["Trả kết quả cũ, không cộng trừ thêm"]
    J -- "Chưa đủ bằng chứng" --> C
    J -- "Hợp lệ" --> L["Cập nhật đúng vật lý, chất lượng hoặc quyền liên quan"]
    L --> M["Đối chiếu từng kho, toàn mạng và sổ tiền riêng"]
    M --> N["Bàn giao số khả dụng kèm bằng chứng và giới hạn"]
```

## 3. Bộ dữ kiện gốc của ca hai kho

### 3.1. Ảnh chụp cùng mốc

Tại mốc `M0`, nguồn có thẩm quyền đã chốt cùng một kỳ dữ liệu cho hai kho. Không có chứng từ đang truyền dở trong ảnh chụp được dùng cho bài. Mọi lượng giữ nêu dưới đây đang hiệu lực và được bảo vệ bằng hàng đạt tại kho tương ứng.

| Dữ kiện `AO-BL-M` tại `M0` | KHO-A | KHO-B | Toàn bộ hai kho |
| :--- | ---: | ---: | ---: |
| Vật lý `P` | 18 | 14 | 32 |
| Cách ly | 2 | 1 | 3 |
| Hỏng | 1 | 1 | 2 |
| Không được bán `U` | 3 | 2 | 5 |
| Đạt điều kiện `E = P − U` | 15 | 12 | 27 |
| Giữ cho đơn cũ `F` | 6 | 4 | 10 |
| Giữ tạm cũ `T` | 2 | 1 | 3 |
| Dự phòng `S` | 2 | 1 | 3 |

Các lượng `F` và `T` trong bảng thuộc **những giao dịch khác** với đơn sắp luyện. Trong toàn bộ ca chính, chúng không tự hết hạn, không xuất và không bị hủy. Đó là giả định nhằm cô lập tác động của đơn mới; không phải gợi ý bỏ qua hết hạn khi triển khai thật.

### 3.2. Đơn khách muốn đặt

Khách xác nhận ý định mua `PI-2110`, muốn mua 7 chiếc `AO-BL-M`. Chính sách của lần mua:

- Cho phép chia một dòng thành hai nhóm giao, tối đa hai kho.
- Khách đã đồng ý nhận tách; phí giao tổng là 30.000 đồng cho cả đơn, không nhân theo số kho.
- Phương án dự kiến: lấy 3 chiếc từ `KHO-A`, 4 chiếc từ `KHO-B`.
- Giá một chiếc trước giảm là 200.000 đồng; giảm toàn dòng 140.000 đồng cho 7 chiếc.
- Mức giảm được chốt đều 20.000 đồng mỗi chiếc; giá trị hàng thực trả mỗi chiếc là 180.000 đồng.
- Tổng hàng thực trả là 1.260.000 đồng; cộng phí giao, tổng cần thu là 1.290.000 đồng.
- Sau chấp nhận, hủy trước xuất hoặc trả hợp lệ hoàn theo phân bổ gốc 180.000 đồng mỗi chiếc. Ca này không thu hồi ưu đãi trên phần khách giữ và không hoàn phí giao.
- Các con số tiền đã gồm các thành phần cần tính trong ca; không cộng thêm thuế hoặc phí giả định khác.

Dữ kiện tương lai sẽ được xử lý tuần tự, không suy ngược để thay ảnh chụp `M0`:

1. Chốt đúng một quyền giữ gồm A × 3 và B × 4, hình thành đơn `O-2110`.
2. Thu thành công đúng một khoản `PAY-2110` là 1.290.000 đồng.
3. Xuất A × 3 trong nhóm `G-A`; sau đó xuất B × 2 trong nhóm `G-B`.
4. Khách hủy hợp lệ B × 2 còn chưa xuất.
5. Khách đã nhận 5 chiếc, sau đó trả 1 chiếc nguồn `G-A` nhưng gửi về `KHO-B`.
6. Kho B nhận trả, cách ly kiểm tra; kết quả cuối cùng là đạt và được mở bán lại.

Đây là một lần trả riêng sau giao, không phải một cách diễn đạt khác của hai chiếc đã hủy.

## 4. Bước tính đầu tiên: số có thể nhận thêm ở từng kho

Tại `M0`, kho A:

```text
E_A = 18 − 3 = 15
R_A = 6 + 2 = 8
N_A = 15 − 8 − 2 = 5
A_A = 5 chiếc
```

Kho B:

```text
E_B = 14 − 2 = 12
R_B = 4 + 1 = 5
N_B = 12 − 5 − 1 = 6
A_B = 6 chiếc
```

Với điều kiện các bể nguồn độc lập, cùng biến thể, cùng đơn vị, cùng mốc và chính sách cho phép tách, tổng khả dụng bán ngay là:

```text
A_mang = 5 + 6 = 11 chiếc
```

Số 11 không có nghĩa mỗi khách chắc chắn được mua 11. Nếu khách khác chốt quyền trước, nguồn còn lại sẽ thay đổi. Nó cũng không phải số tối đa cho mọi kiểu giao hàng.

| Câu hỏi của khách | Kết quả từ ảnh chụp `M0` | Vì sao |
| :--- | :--- | :--- |
| Mua 7 chiếc, cho phép chia hai kho như đề | Có phương án khả thi A × 3, B × 4 | Không kho nào bị cấp quá phần khả dụng |
| Mua 7 chiếc, bắt buộc từ một kho | Chưa có phương án đáp ứng | A chỉ có 5, B chỉ có 6 |
| Mua 11 chiếc, cho phép hai kho | Ảnh chụp cho thấy phương án A × 5, B × 6 | Chỉ được cam kết sau khi chốt quyền hiệu lực |
| Mua 12 chiếc từ hàng hiện có | Không đủ trong mô hình bài | Không được dùng hàng cách ly hoặc dự phòng để ép đủ |

Nếu nhà bán có chính sách đặt trước, yêu cầu 12 có thể được đưa sang một đề nghị khác với lịch, quyền nguồn và tiền riêng. Không được lặng lẽ đổi “bán ngay” thành “chờ hàng” mà vẫn trả cùng một cam kết cho khách.

## 5. Chốt phương án và quyền giữ mà không trừ hai lần

### 5.1. Kiểm tra phương án

Phương án `AL-2110-v1` được khách chấp nhận trong phạm vi giao tách:

| Phần cấp phát | Kho | Lượng đề nghị | Khả dụng ngay trước chốt | Đạt về lượng? |
| :--- | :--- | ---: | ---: | :--- |
| `AL-2110-A` | KHO-A | 3 | 5 | Có |
| `AL-2110-B` | KHO-B | 4 | 6 | Có |
| Tổng | Hai kho | 7 | 11 | Có, đồng thời từng kho đều đủ |

Tổng đúng nhưng từng kho sai vẫn là phương án sai. Ví dụ A × 6 và B × 1 có tổng 7 nhưng vượt 1 chiếc tại A. Không được cho phép chỉ vì toàn mạng còn 11.

Tại điểm chốt, nguồn có thẩm quyền phải kiểm tra lại và ghi nhận quyền giữ. Bài không quy định thuật toán khóa hay công nghệ lưu trữ. Yêu cầu nghiệp vụ là: hoặc có đủ các phần quyền cần cho cam kết đang chấp nhận, hoặc có một kết quả chưa chấp nhận/không đủ cùng cách tiếp tục hay bù rõ ràng. Không trả “đặt thành công đủ 7” khi mới bảo vệ A × 3.

### 5.2. Bảng quyền theo phần kho

Sau khi chấp nhận, quyền `H-2110` có hai phần:

| Quyền cha | Phần quyền | Mã hàng | Kho | Lượng hiệu lực chưa xuất |
| :--- | :--- | :--- | :--- | ---: |
| H-2110 | H-2110-A | AO-BL-M | KHO-A | 3 |
| H-2110 | H-2110-B | AO-BL-M | KHO-B | 4 |

H-2110 có tổng 7 để tra cứu. **Không có thêm 7 chiếc giữ khác ở cấp toàn mạng.** Khi tính từng kho, trừ các phần con; khi tính toàn mạng, cộng các phần con hoặc đọc số cha đã đối chiếu, không làm cả hai.

Sau chốt:

```text
A_A = 15 − (8 + 3) − 2 = 2
A_B = 12 − (5 + 4) − 1 = 2
A_mang = 4
```

Tổng khả dụng giảm 7, đúng lượng mới bảo vệ. Chuyển một giữ tạm của chính lần mua sang giữ cho đơn đã chấp nhận chỉ đổi loại quyền, không tạo thêm một quyền độc lập với cùng 7 chiếc.

### 5.3. Gửi lại không phải mua thêm

Nếu `PI-2110` cùng dữ kiện được gửi lại sau khi phản hồi bị mất, kết quả phải liên kết lại `O-2110` và quyền đã chốt. Các số mới vẫn là A = 2, B = 2; không trừ thêm 3 và 4.

Nếu cùng mã yêu cầu nhưng giỏ đổi từ 7 thành 8, đó là xung đột nội dung cần xử lý theo hợp đồng xác nhận, không tự sửa quyền cũ thành 8. Một lần mua thêm có chủ đích phải có lần xác nhận mới và kiểm tra nguồn hiện tại. Hai trường hợp không được nhận diện chỉ bằng khoảng thời gian giữa hai cú bấm.

## 6. Theo dấu xuất từng phần và hủy phần còn lại

### 6.1. Quy tắc xuất đối với công thức gộp

Khi 3 chiếc của `H-2110-A` được xuất khỏi A:

- `P_A` giảm 3 vì hàng rời kho.
- `E_A` giảm 3 vì phần xuất là hàng đạt.
- Phần giữ còn hiệu lực của `O-2110` tại A giảm 3, về 0.
- Giữ cho đơn cũ và mức dự phòng không đổi.

Khả dụng tại A không giảm thêm ở bước xuất:

```text
Trước xuất: P = 18, U = 3, R = 11, S = 2 → A = 2
Sau xuất:   P = 15, U = 3, R = 8,  S = 2 → A = 2
```

Đó không phải hàng được cộng lại. Hàng đã bị loại khỏi quyền bán ngay từ khi giữ; khi xuất, cả vật lý và quyền giữ chưa xuất cùng giảm nên số khả dụng giữ nguyên.

Nếu chỉ trừ vật lý nhưng để nguyên quyền giữ 3, hệ thống tính âm hoặc thiếu giả. Nếu chỉ giải phóng quyền giữ nhưng chưa trừ vật lý trong cùng bản số nhất quán, hệ thống có thể thấy thừa 3 và bán hàng đã rời kho. Trường hợp cập nhật hai nguồn lệch nhịp cần được nhận diện là ảnh chụp chưa đủ nhất quán để cam kết, không nên sửa số bằng một khoản điều chỉnh tùy ý.

### 6.2. Xuất kho B từng phần

Kho B mới xuất 2 trong 4 chiếc giữ cho đơn:

```text
P_B = 14 − 2 = 12
U_B = 2
E_B = 10
R_B = 5 quyền cũ + 2 quyền O-2110 còn chưa xuất = 7
S_B = 1
A_B = 10 − 7 − 1 = 2
```

Mã dòng đơn vẫn là một dòng 7 chiếc. Nhóm `G-B` hoặc chứng từ xuất cần chỉ rõ phần lượng đã dùng; không tạo một dòng hàng mới làm mất quan hệ giá, ưu đãi hoặc quyền hủy của phần còn lại.

### 6.3. Hủy đúng hai chiếc chưa xuất

Khách được chấp thuận hủy 2 chiếc còn giữ tại B. Quyết định `CAN-2110-1` chỉ tác động phần chưa xuất:

- Lượng hủy tăng 2.
- Phần quyền `H-2110-B` còn hiệu lực giảm từ 2 về 0.
- Vật lý `P_B` không đổi vì hai chiếc đó chưa rời kho.
- Khả dụng B tăng 2, từ 2 lên 4.
- Nghĩa vụ hoàn do hủy là `2 × 180.000 = 360.000` đồng.

Tạo nghĩa vụ hoàn, khởi tạo lần thử và nhận kết quả hoàn là các bước khác nhau. Việc giải phóng đúng phần hàng chưa xuất không được lặp thêm khi có thông báo hoàn thành công. Ngược lại, nhãn “hoàn tiền” không chứng minh mọi chiếc của đơn đã quay về kho.

Nếu xác nhận bàn giao và yêu cầu hủy cạnh tranh trên cùng hai chiếc, cần xác định quyết định có hiệu lực trên đúng phần lượng. Ca chính giả định hủy thắng trước xuất, vì vậy không có chứng từ xuất hợp lệ cho hai chiếc đã hủy. Không dùng tổng giao toàn đơn để che việc cùng một phần vừa hủy vừa xuất.

## 7. Nhận trả tại kho khác: tăng vật lý chưa chắc tăng bán được

### 7.1. Nguồn bán và nơi nhận trả có thể khác nhau

Khách đã nhận 5 chiếc: 3 từ `G-A`, 2 từ `G-B`. Khách trả 1 chiếc thuộc nguồn `G-A` về `KHO-B` theo chính sách nhà bán cho phép.

Hồ sơ `RET-2110-1` cần liên kết:

| Thông tin | Giá trị của ca |
| :--- | :--- |
| Đơn và dòng nguồn | O-2110, AO-BL-M |
| Nguồn quyền trả | Một chiếc đã giao trong G-A |
| Kho đã xuất nguồn | KHO-A |
| Kho thực nhận trả | KHO-B |
| Lượng cho phép trả | 1 |
| Lượng thực nhận | 1 sau khi có chứng từ nhận |
| Giá trị hàng được hoàn | 180.000 đồng theo phân bổ gốc |
| Kết quả kiểm tra ban đầu | Chờ kiểm tra, chưa bán |
| Kết quả kiểm tra cuối ca | Đạt, được mở bán lại |

Không cộng trả vào A chỉ vì A là kho xuất. Cũng không sửa `G-A` từ giao 3 thành giao 2 để thể hiện khách giữ ít đi. Giao lịch sử, nhận trả và lượng khách còn giữ là các chỉ tiêu khác nhau.

### 7.2. Lúc kho B mới nhận

Trước nhận trả, B có `P = 12`, `U = 2`, `E = 10`, `R = 5`, `S = 1`, `A = 4`.

Nhận 1 chiếc chờ kiểm tra:

```text
P_B = 13
U_B = 3    # thêm một chiếc chờ kiểm tra
E_B = 10
R_B = 5
S_B = 1
A_B = 4
```

Tồn vật lý tăng 1 nhưng khả dụng không tăng. Nếu cập nhật P ngay rồi đợi đợt sau mới ghi U, một màn hình có thể công bố sai khả dụng 5 trong khoảng dữ liệu chưa hoàn chỉnh. Bộ đặc tả cần quy định căn cứ công bố và điểm nhất quán, không coi điều đó là bình thường chỉ vì cuối ngày sẽ đúng.

### 7.3. Sau khi kiểm tra đạt

Chứng từ `QC-2110-1` xác nhận chiếc trả đạt điều kiện bán lại:

```text
P_B = 13   # không có thêm một lần nhận vật lý
U_B = 2    # chuyển một chiếc ra khỏi chờ kiểm tra
E_B = 11
R_B = 5
S_B = 1
A_B = 5
```

Lần kiểm tra chỉ đổi phân loại. Không cộng P thêm 1 lần nữa. Thông báo `QC-2110-1` gửi trùng cũng không chuyển thêm một chiếc khác ra khỏi cách ly.

Nhánh độc lập: nếu kiểm tra kết luận hỏng và chính sách vẫn hoàn cho khách, B vẫn có `P = 13`, `U = 3`, `A = 4`. Khoản hoàn 180.000 có thể đúng theo chính sách của nhánh đó, nhưng không tạo quyền bán lại chiếc hỏng. Không cộng dồn nhánh hỏng với nhánh đạt của ca chính.

## 8. Ví dụ hoàn chỉnh: bảng diễn tiến và hồ sơ đối chiếu O-2110

### 8.1. Ảnh chụp từng kho

Trong bảng sau, `R` gồm quyền cũ cộng phần `O-2110` còn hiệu lực chưa xuất. Mỗi dòng là một ảnh chụp nhất quán **sau** nghiệp vụ được mô tả.

| Mốc | Nghiệp vụ đã có hiệu lực | A: P | A: U | A: R | A: S | A: khả dụng | B: P | B: U | B: R | B: S | B: khả dụng |
| :--- | :--- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| M0 | Ảnh chụp đầu | 18 | 3 | 8 | 2 | 5 | 14 | 2 | 5 | 1 | 6 |
| M1 | Giữ A × 3, B × 4 và chấp nhận đơn | 18 | 3 | 11 | 2 | 2 | 14 | 2 | 9 | 1 | 2 |
| M2 | Thu PAY-2110 thành công | 18 | 3 | 11 | 2 | 2 | 14 | 2 | 9 | 1 | 2 |
| M3 | Xuất G-A: 3 chiếc | 15 | 3 | 8 | 2 | 2 | 14 | 2 | 9 | 1 | 2 |
| M4 | Xuất G-B: 2 chiếc | 15 | 3 | 8 | 2 | 2 | 12 | 2 | 7 | 1 | 2 |
| M5 | Hủy B × 2 chưa xuất | 15 | 3 | 8 | 2 | 2 | 12 | 2 | 5 | 1 | 4 |
| M6 | Nhận trả 1 tại B, chờ kiểm tra | 15 | 3 | 8 | 2 | 2 | 13 | 3 | 5 | 1 | 4 |
| M7 | Kiểm tra đạt, mở bán lại | 15 | 3 | 8 | 2 | 2 | 13 | 2 | 5 | 1 | 5 |

Từ M0 tới M7, khả dụng toàn mạng lần lượt là 11, 4, 4, 4, 4, 6, 6 và 7. Số lượng tăng ở bước hủy và bước kiểm tra đạt; không tăng chỉ vì thu tiền, nhận thông báo giao hoặc phát sinh hoàn tiền.

### 8.2. Kiểm tra vật lý toàn mạng

Không có nhập mua, điều chuyển hay biến động khác trong ca:

```text
Vật lý cuối = vật lý đầu − đã xuất + thực nhận trả
            = 32 − 5 + 1
            = 28 chiếc
```

Đối chiếu theo kho: A còn 15, B còn 13, tổng 28. Một chiếc chuyển nguồn từ kho xuất A sang kho nhận trả B đã được phản ánh đúng nơi.

Không được dùng “khách giữ 4” thay cho đã xuất 5 trong phép bảo toàn vật lý. Nếu lấy 32 − 4 + 1, sẽ tính chiếc trả hai lần và ra sai 29.

### 8.3. Kiểm tra hàng đạt và quyền

```text
E cuối = (15 − 3) + (13 − 2) = 23
R cũ còn hiệu lực = 8 + 5 = 13
R của O-2110 còn chưa xuất = 0
S toàn mạng = 2 + 1 = 3
A toàn mạng = 23 − 13 − 3 = 7
```

Quyền 7 chiếc của đơn đã được tiêu thụ bởi xuất 5 và giải phóng bởi hủy 2. Nhận trả 1 không phục hồi quyền giữ cho chính đơn gốc; nó đi qua kho thực nhận và kiểm tra để trở thành nguồn hàng mới có thể bán.

### 8.4. Kiểm tra dòng đơn và tiền

| Chỉ tiêu của O-2110 | Số lượng hoặc số tiền cuối ca |
| :--- | ---: |
| Đã chấp nhận ban đầu | 7 chiếc |
| Hủy trước xuất | 2 chiếc |
| Giao thành công lịch sử | 5 chiếc |
| Nhận trả sau giao | 1 chiếc |
| Khách còn giữ | 4 chiếc |
| Đã thu thành công | 1.290.000 đồng |
| Hoàn do hủy, đã thành công | 360.000 đồng |
| Hoàn do trả, đã thành công | 180.000 đồng |
| Tổng đã hoàn thành công | 540.000 đồng |
| Thu ròng sau hoàn | 750.000 đồng |

```text
4 chiếc khách giữ × 180.000 + phí giao không hoàn 30.000 = 750.000
```

Ở đoạn chưa có kết quả hoàn, phải trình bày riêng nghĩa vụ và số đang xử lý. Không nói thu ròng thực tế đã giảm khi mới duyệt hoàn. Dù khoản hoàn chờ hay thành công, các cột tồn không tự đổi thêm nếu không có một nghiệp vụ hàng tương ứng.

### 8.5. Vì sao chọn cách bàn giao này và xử lý nhánh biên ra sao?

Các dữ kiện mục 3, phép tính mục 4–7 và bảng M0–M7 tạo thành một sản phẩm đầu-cuối: từ căn cứ nhận 7 chiếc đến hồ sơ giao 5, hủy 2, nhận trả 1 và số khả dụng cuối. Khi bàn giao, giữ bốn lựa chọn thiết kế sau thay vì chỉ đưa số tổng 7:

1. **Dùng ảnh chụp có cùng hợp đồng và cùng mốc:** phép cộng 5 + 6 chỉ có nghĩa khi hai nguồn độc lập và cùng đơn vị. Cách này chặn việc cộng tồn kho ảo hoặc ghép bản số trước xuất với bản số sau nhận để tạo một lượng chưa từng tồn tại.
2. **Giữ quan hệ quyền cha–con nhưng tính ở một cấp:** `H-2110` giải thích toàn ý định mua, còn `H-2110-A/B` chứng minh nguồn 3/4. Đối chiếu tổng con bằng cha giúp truy vết mà không biến quyền 7 thành 14 hoặc che một kho cấp quá mức.
3. **Tách nhận vật lý khỏi quyết định chất lượng:** `RET-2110-1` tăng P tại B, còn `QC-2110-1` mới chuyển một phần ra khỏi U. Vì vậy bảng giải thích được cả khoảng chờ kiểm tra và việc nhận trả khác kho, thay vì chỉ làm đúng số cuối ngày.
4. **Giữ sổ quyền tiền độc lập với sổ hàng:** hoàn 360.000 do hủy và 180.000 do trả dựa trên các đơn vị thực trả 180.000. Cách này giữ đúng quyền lợi khi hàng trả không bán lại được, đồng thời không cộng tồn lần nữa sau thông báo hoàn thành công.

Nhánh ngoại lệ của chính hồ sơ: nếu `QC-2110-1` kết luận chiếc trả hỏng thay vì đạt, bản cuối phải là A khả dụng 2, B khả dụng 4, tổng 6; P toàn mạng vẫn 28, nhưng U toàn mạng là 6 và E là 22. Nếu chính sách của nhánh vẫn hoàn chiếc lỗi, tổng hoàn vẫn 540.000 và thu ròng vẫn 750.000. Không dùng kết quả tiền để ép khả dụng thành 7, và không đồng thời áp dụng cả nhánh đạt lẫn nhánh hỏng cho cùng chiếc.

Bốn điểm nghiệm thu của bản bàn giao có thể ghi gọn:

| Cho trước | Khi | Thì |
| :--- | :--- | :--- |
| M1 đã có quyền A × 3 và B × 4 | PI-2110 cùng dữ kiện được gửi lại | Vẫn cùng O-2110 và quyền 7; không giữ thêm |
| B còn đúng 2 chiếc của đơn chưa xuất | CAN-2110-1 có hiệu lực | R_B giảm 2, P_B không đổi; nghĩa vụ hoàn do hủy chỉ có một |
| Chiếc nguồn G-A được nhận tại B | Ghi RET-2110-1 lần đầu | Chỉ P_B và U_B tăng 1; khả dụng chưa tăng |
| QC đã có một kết quả hiệu lực | Nhận lại thông báo cùng chứng từ | Không cộng P hoặc chuyển thêm chiếc ra khỏi U; giữ đúng nhánh đạt hay hỏng đã xác minh |

## 9. Những nhánh buộc người tính dừng phép cộng đơn giản

### 9.1. Điều chuyển giữa hai kho không tạo thêm hàng toàn mạng

Nhánh độc lập, không nối vào M7: A có 5 chiếc bán được và B có 6. Nhà bán điều chuyển 2 chiếc chưa gắn quyền giữ từ A sang B. Khi thực xuất khỏi A, lượng hiện có tại A giảm; B chưa được tăng vật lý cho tới khi có bằng chứng thực nhận.

| Giai đoạn | A hiện diện | Đang chuyển | B hiện diện | Tổng hiện diện + đang chuyển |
| :--- | ---: | ---: | ---: | ---: |
| Trước chuyển | 5 | 0 | 6 | 11 |
| A đã xuất, B chưa nhận | 3 | 2 | 6 | 11 |
| B nhận đủ và đạt | 3 | 0 | 8 | 11 |

Bảng đã giản lược các lớp quyền để tập trung vào chuyển kho. Hai chiếc đang chuyển không phải hai chiếc ở A cộng thêm hai chiếc dự kiến ở B. Khả dụng bán ngay trên hàng hiện diện có thể giảm tạm trong hành trình, dù tổng hàng toàn mạng kể cả đang chuyển không đổi.

Nếu cho phép bán theo hàng đang chuyển, phải có chính sách nguồn tương lai, thời điểm, quyền ưu tiên và cách xử lý thiếu riêng. Không cộng nó vào bán ngay chỉ vì dự kiến chắc chắn sẽ tới.

### 9.2. Kho ảo không phải kho vật lý thứ ba

Nếu một kênh hiển thị `WEB-A = 5` và một kênh khác `APP-A = 5`, cả hai cùng đọc nguồn KHO-A tại M0, tổng nguồn của A vẫn là 5 chứ không phải 10. Hạn mức kênh có thể giới hạn quyền của từng kênh nhưng không tự nhân đôi nguồn.

Người phân tích cần sơ đồ ánh xạ bể nguồn, không chỉ danh sách tên kho trên màn hình. Khi hai góc nhìn chồng nhau, bài toán là phân phối quyền trên một nguồn dùng chung, không phải cộng hai kho độc lập.

### 9.3. Một kho âm không được kho kia che mất

Nhánh độc lập: A có `E_A = 4`, `R_A = 6`, `S_A = 0` nên `N_A = −2`; B có `E_B = 9`, `R_B = 2`, `S_B = 1` nên `N_B = 6`. Hai chiếc thiếu ở A trong nhánh này là thiếu hàng bảo vệ quyền đã giữ, không chỉ thiếu mức dự phòng. Nếu lấy `max(0, −2) + max(0, 6) = 6`, con số công bố cho đơn mới vẫn chưa trả lời việc hai nghĩa vụ thiếu ở A có được quyền chuyển nguồn sang B hay không.

Cần giữ cảnh báo âm và xác định chính sách bảo vệ cam kết cũ trước nhận đơn mới. Nếu nghĩa vụ A có quyền dùng B và đã được phê duyệt chuyển, phải chuyển hoặc dành nguồn đúng phạm vi, không bán cả 6 của B rồi mới tìm hàng cho A. Nếu không chuyển được, thiếu tại A là ngoại lệ riêng, không tự coi tổng ròng toàn mạng 4 là một phương án giao đúng.

### 9.4. Bản số lệch kỳ hoặc không rõ nguồn

A được chốt sau xuất, B được chốt trước một đợt nhận không nhất thiết tạo một thời điểm tổng mạng có thật. Không đủ căn cứ thì cần nhãn dữ liệu, kết quả chưa xác định hoặc kiểm tra nguồn có thẩm quyền. Không khẳng định “còn 7” chỉ vì bảng tính không có lỗi cú pháp.

### 9.5. Chất lượng thay đổi trên phần đã giữ

Nếu một lô đang bảo vệ đơn cũ bị cách ly, lượng hàng tốt giảm nhưng quyền giao cho khách không biến mất. Không giải phóng giữ rồi mở bán lại chính hàng bị chặn. Cần xác định phần thiếu, tạm ngừng hứa thêm theo phạm vi ảnh hưởng và tìm phương án thay nguồn hoặc xử lý cam kết với khách.

## 10. Bản bàn giao để kho, bán hàng và kiểm thử cùng dùng

### 10.1. Ba bảng tối thiểu

**Bảng ảnh chụp nguồn:** giữ mã biến thể, đơn vị, kho vật lý, kỳ dữ liệu, P/U/F/T/S, số dư trước chặn, khả dụng và cảnh báo. Nếu số nguồn vốn đã ròng, phải ghi rõ công thức khác thay vì tái dùng công thức bài một cách máy móc.

**Bảng phân bổ quyền:** liên kết ý định mua, đơn/dòng, quyền cha, các phần kho, lượng ban đầu, lượng chưa xuất hiệu lực, lượng đã xuất và lượng giải phóng. Có quan hệ cha–con để không trừ hai lần.

**Bảng chứng từ biến động:** mỗi nghiệp vụ nêu sự kiện nguồn, mã đối tượng, kho thực tế, phần lượng, tác động vật lý, tác động phân loại và tác động quyền. Lần truyền thông báo không thay thế danh tính chứng từ nghiệp vụ.

Một dòng bàn giao có thể viết:

```text
Đơn O-2110, dòng AO-BL-M, quyết định CAN-2110-1:
- Phạm vi: 2 chiếc thuộc H-2110-B còn chưa xuất tại KHO-B.
- Trước: P=12, U=2, R=7, S=1, A=2.
- Sau:   P=12, U=2, R=5, S=1, A=4.
- Nghĩa vụ tiền: hoàn 360.000 theo phân bổ chốt của hai chiếc.
- Gửi lại cùng quyết định: trả kết quả cũ; không giải phóng và không hoàn thêm.
```

Dòng trên đủ để người kiểm thử tìm dữ liệu, tái tính và xác định phạm vi tác động. Câu “hủy xong thì cộng tồn” không đủ vì chưa biết phần nào, kho nào và đã xuất hay chưa.

### 10.2. Tiêu chí nghiệm thu gắn số liệu

| Mã | Cho trước và tác động | Kết quả phải chứng minh |
| :--- | :--- | :--- |
| AC01 | Dữ kiện M0 theo nguồn gộp | A = 5, B = 6, tổng 11 |
| AC02 | Khách mua 7, không cho phép chia kho | Không hứa đủ từ một kho; không lấy tổng 11 làm bằng chứng |
| AC03 | Chốt phương án A × 3, B × 4 | Tổng giữ mới 7, khả dụng còn A = 2, B = 2 |
| AC04 | Gửi lại PI-2110 cùng dữ kiện | Vẫn một O-2110, một quyền cha và hai phần kho, không giữ thêm |
| AC05 | Quyền cha 7 được phân xuống 3 và 4 | Tổng lượng bị trừ là 7, không phải 14 |
| AC06 | Xuất A × 3 | A: P = 15, R = 8, khả dụng vẫn 2 |
| AC07 | Xuất B × 2 trong phần giữ 4 | B: P = 12, R = 7, khả dụng vẫn 2 |
| AC08 | Chấp thuận hủy B × 2 chưa xuất | B: P không đổi, R còn 5, khả dụng lên 4 |
| AC09 | Gửi lại CAN-2110-1 | Không giải phóng thêm 2 và không tạo nghĩa vụ hoàn thứ hai |
| AC10 | Thông báo PAY-2110 lặp | Tổng đã thu vẫn 1.290.000; các cột tồn không đổi |
| AC11 | Nhận trả nguồn G-A tại B | Chỉ P_B tăng, không P_A; có nguồn quyền trả |
| AC12 | Hàng trả chờ kiểm tra | B: P = 13, U = 3, khả dụng vẫn 4 |
| AC13 | Kiểm tra đạt một lần | B: P = 13, U = 2, khả dụng 5; thông báo lặp không tăng tiếp |
| AC14 | Đối chiếu cuối ca | Vật lý 28, hàng đạt 23, giữ cũ 13, dự phòng 3, khả dụng 7 |
| AC15 | Đối chiếu tiền cuối ca | Hoàn 540.000; thu ròng 750.000 = hàng khách giữ 720.000 + phí 30.000 |
| AC16 | Thử ảnh chụp lệch kỳ hoặc nguồn âm | Hiện rõ hạn chế/cảnh báo và xử lý cam kết; không âm thầm ép cân |

Các kiểm tra phải có dữ liệu từng kho. Kiểm tra riêng tổng 7 cuối ca có thể bỏ sót một kho bị cộng nhầm và kho kia bị trừ nhầm cùng lượng.

## Lỗi thường gặp và cách sửa

| Cách làm sai | Hệ quả trong ca hai kho | Cách sửa để kiểm chứng được |
| :--- | :--- | :--- |
| Lấy P_A + P_B làm lượng nhận thêm | Bán cả hàng hỏng, cách ly và hàng đã hứa | Tách U, quyền giữ và dự phòng theo đúng nguồn |
| Trừ quyền giữ vào số nguồn đã ròng | Thiếu giả, từ chối khách dù còn nguồn | Xác nhận hợp đồng cột trước khi áp công thức |
| Trừ quyền cha rồi trừ tiếp phần kho | H-2110 bị tính 14 thay vì 7 | Chọn một cấp tổng hợp và đối chiếu cha bằng tổng con |
| Chỉ kiểm tổng phương án | Có thể cấp A × 6 dù A chỉ còn 5 | Kiểm từng nguồn và các ràng buộc giao |
| Xuất hàng nhưng giữ R chưa xuất nguyên vẹn | Cùng lượng bị trừ hai lần | Tách phần đã xuất khỏi quyền chưa xuất tại cùng mốc nhất quán |
| Hủy phần chưa xuất rồi cộng P | Tạo thêm hàng vật lý không có thật | Hủy giải phóng R; chỉ chứng từ nhận mới tăng P |
| Nhận trả về kho xuất trên giấy | A tăng dù hàng đang ở B | Ghi kho thực nhận và giữ liên kết nguồn giao riêng |
| Duyệt trả là mở bán ngay | Hàng chưa về hoặc chưa kiểm tra bị bán | Tách duyệt, thực nhận, kiểm tra và mở bán |
| Kiểm tra đạt rồi cộng P thêm lần nữa | Một chiếc trả tạo hai chiếc vật lý | Chỉ chuyển U sang E, P không đổi |
| Hoàn tiền thành công thì cộng tồn | Tiền làm phát sinh hàng không có chứng từ | Tồn và tiền có đối tượng, bằng chứng và điều kiện riêng |
| Cộng hai kho ảo đọc cùng nguồn | Nhân đôi quyền bán đa kênh | Ánh xạ tên kho/kênh về bể nguồn vật lý |
| Chặn số âm về 0 rồi quên thiếu cam kết cũ | Kho khác bị bán hết trước khi bù phần đã hứa | Lưu N và ngoại lệ, bảo vệ quyền nguồn trước công bố thêm |

## Bài thực hành

Các bài dưới đây **không nối tiếp nhau và không nối tiếp M7**. Mỗi bài có bộ số riêng. Tất cả dùng chiếc, cùng một biến thể, số vật lý gộp và các lớp loại trừ không trùng trừ khi đề nói khác.

### Bài 1. Tính đúng rồi mới quyết định có chia kho không

Dữ kiện:

| Kho | P | U | F | T | S |
| :--- | ---: | ---: | ---: | ---: | ---: |
| C | 20 | 4 | 7 | 2 | 1 |
| D | 12 | 1 | 3 | 1 | 2 |

Khách muốn 8 chiếc. Hãy tính khả dụng từng kho, tổng mạng, rồi đưa hai kết luận: khách chấp nhận giao từ hai kho; khách bắt buộc một kho. Với nhánh cho phép tách, đề xuất phương án hợp lệ và tính số còn lại sau chốt. Không dùng dự phòng cho lần mua này.

<details>
<summary>Tự đối chiếu bài 1</summary>

C có `20 − 4 − 7 − 2 − 1 = 6`; D có `12 − 1 − 3 − 1 − 2 = 5`; tổng 11. Khách cho phép tách có thể lấy C × 4 và D × 4, sau chốt còn C = 2, D = 1. Đó là một phương án hợp lệ, không phải phương án duy nhất.

Nếu bắt buộc một kho, 8 vượt cả 6 lẫn 5 nên chưa có phương án. Tổng 11 không chứng minh một kho có đủ 8. Cần trả kết quả không đáp ứng theo chính sách hoặc đề nghị thay đổi phương án để khách xác nhận, không tự chia ngầm.

</details>

### Bài 2. Xuất một phần rồi hủy phần giữ còn lại

Hai kho bắt đầu:

| Kho | P | U | R cũ hiệu lực | S |
| :--- | ---: | ---: | ---: | ---: |
| E | 16 | 2 | 5 | 1 |
| F | 13 | 1 | 4 | 1 |

Đơn mới giữ E × 3 và F × 4. Sau đó E xuất đủ 3, F xuất 1, rồi chấp thuận hủy 3 chiếc chưa xuất tại F. Không có biến động khác. Yêu cầu:

1. Tính khả dụng đầu, sau giữ và sau xuất.
2. Tính P/R/khả dụng cuối từng kho.
3. Nêu tác động khi nhận lại thông báo của quyết định hủy.
4. Giá đã chốt là 150.000 đồng mỗi chiếc sau mọi giảm; phí giao 20.000 không hoàn. Tính tiền gốc và nghĩa vụ hoàn do hủy.

<details>
<summary>Tự đối chiếu bài 2</summary>

- Đầu: E = `16 − 2 − 5 − 1 = 8`; F = `13 − 1 − 4 − 1 = 7`.
- Sau giữ: R_E = 8, A_E = 5; R_F = 8, A_F = 3.
- E xuất 3: P_E = 13, R_E = 5, A_E vẫn 5. F xuất 1: P_F = 12, R_F = 7, A_F vẫn 3.
- Hủy F × 3 chưa xuất: P_F vẫn 12, R_F = 4, A_F = `12 − 1 − 4 − 1 = 6`. E không đổi.
- Cuối: P toàn mạng = 25, đã xuất 4 từ vật lý đầu 29; R cũ còn 9, không còn quyền mới chưa xuất. Tổng khả dụng là 11.
- Thông báo hủy lặp không thay đổi lượng hoặc nghĩa vụ. Đơn ban đầu 7 chiếc có tổng `7 × 150.000 + 20.000 = 1.070.000`. Hủy 3 tạo nghĩa vụ hoàn 450.000; sau hoàn thành công giữ 620.000, bằng 4 chiếc đã xuất × 150.000 + 20.000.

Không cộng P_F khi hủy vì ba chiếc chưa từng rời kho.

</details>

### Bài 3. Trả về kho khác, một đạt và một hỏng

Trước nhận trả, kho G có P = 10, U = 1, R = 3, S = 1. Kho H có P = 9, U = 1, R = 2, S = 1. Khách trả hai chiếc đã giao từ G, nhưng cả hai được thực nhận tại H. Lúc nhận, cả hai chờ kiểm tra. Sau đó một chiếc đạt mở bán, chiếc kia hỏng tiếp tục bị chặn. Chính sách cho hoàn cả hai, mỗi chiếc thực trả 180.000 đồng; đã xác minh quyền trả đủ 2 và có khoản thu gốc còn đủ hạn mức.

Hãy lập số ở ba mốc: trước nhận, mới nhận, kiểm tra xong. Chỉ rõ vật lý và khả dụng từng kho, tổng hoàn hợp lệ và ảnh hưởng của việc thông báo kết quả kiểm tra gửi lại.

<details>
<summary>Tự đối chiếu bài 3</summary>

G có A = `10 − 1 − 3 − 1 = 5` và không đổi trong cả ba mốc vì không nhận trả tại G.

H ban đầu A = `9 − 1 − 2 − 1 = 5`. Mới nhận hai chiếc: P_H = 11, U_H = 3, R_H = 2, S_H = 1 nên A_H vẫn 5. Kiểm tra xong một đạt, một hỏng: P_H vẫn 11, U_H còn 2, A_H = 6. Toàn mạng có vật lý cuối 21 thay vì 19, khả dụng cuối 11 thay vì 10.

Nghĩa vụ hoàn là 360.000 theo chính sách nêu sẵn; không phải chỉ 180.000 vì một chiếc không bán lại được. Ngược lại, được hoàn cả hai không chứng minh cả hai đủ điều kiện bán. Gửi lại cùng chứng từ kiểm tra không cộng thêm P, không giảm thêm U và không tạo khoản hoàn mới.

</details>

### Bài 4. Bàn giao khi hai kênh cùng thấy món cuối

Kho J có P = 7, U = 1, R cũ = 4, S = 1. Kho K có P = 5, U = 1, R cũ = 2, S = 1. WEB và APP cùng nhìn nguồn hai kho này; không có tồn độc lập của từng kênh.

Hai khách cùng muốn mua một chiếc. Khách X chỉ nhận từ J; khách Y chấp nhận J hoặc K. Tại điểm chốt đã xác minh, X nhận quyền cuối tại J; Y được cấp từ K. Phản hồi cho Y bị mất và cùng lần xác nhận được gửi lại. Sau đó Y hủy trước xuất, còn X tiếp tục giữ. Giá Y đã chốt 210.000, phí 15.000; chính sách nhánh này hoàn toàn bộ 225.000 nếu đã thu, hoặc không ghi tiền hoàn thực tế khi chưa thu. Đề không xác nhận trạng thái khoản thu của Y.

Bàn giao:

1. Bảng khả dụng ở đầu, sau hai quyền và sau Y hủy.
2. Vì sao không được cộng WEB + APP thành bốn chiếc?
3. Ba tiêu chí nghiệm thu cho gửi lại, hủy và tiền chưa rõ.
4. Một câu phản hồi nội bộ về khoản tiền mà không tự bịa đã thu hoặc đã hoàn.

<details>
<summary>Tự đối chiếu bài 4</summary>

J ban đầu có `7 − 1 − 4 − 1 = 1`; K có `5 − 1 − 2 − 1 = 1`. Sau cấp X tại J và Y tại K, mỗi kho khả dụng 0; R_J = 5, R_K = 3, vật lý không đổi. Y gửi lại cùng dữ kiện vẫn dùng cùng quyền tại K, không xin thêm từ J hoặc K.

Y hủy trước xuất làm R_K trở về 2, A_K = 1; J vẫn R_J = 5, A_J = 0. Tổng nguồn mở cho mua mới là 1. WEB và APP đọc hai bể J/K chung nên ban đầu có tổng 2, không phải 2 + 2 = 4.

Ba tiêu chí mẫu:

- Cho trước Y đã được cấp K × 1, khi cùng xác nhận được gửi lại, thì liên kết cùng đơn/quyền; tổng giữ vẫn chỉ tăng 1 cho Y, khả dụng không âm.
- Cho trước Y chưa xuất, khi quyết định hủy có hiệu lực và bản tin quyết định được nhận lại, thì K chỉ giải phóng 1 lần; P_K vẫn 5, A_K cuối là 1.
- Cho trước tiền Y chưa có kết quả xác minh, khi xử lý hủy, thì phân biệt trạng thái chưa rõ với chưa thu; không ghi hoàn thành công và không tự khởi tạo nhiều lệnh bù.

Câu bàn giao: “Đã hủy phần Y và giải phóng một chiếc tại K; cần xác minh khoản thu liên kết để quyết định hoàn tối đa 225.000 theo chính sách, hiện chưa có bằng chứng khách đã nhận tiền hoàn.”

</details>

## Câu hỏi tự kiểm tra

Một bản tính đạt yêu cầu phải đọc được theo cả hai chiều. Từ số khả dụng 7 cuối ca chính, người đọc truy về từng kho, từng lớp chất lượng, các quyền cũ, dự phòng và các chứng từ đã tác động. Từ `RET-2110-1`, người đọc đi được tới kho thực nhận B, một lần tăng vật lý, một lần đổi chất lượng và quyền tiền của chiếc nguồn G-A.

Các điểm cần giải thích trong buổi bàn giao:

1. Vì sao có 32 chiếc vật lý nhưng chỉ 11 chiếc mở cho lần mua mới tại M0?
2. Vì sao nhận đơn 7 chiếc để lại 4, nhưng xuất 5 chiếc sau đó không tiếp tục làm 4 giảm thành âm?
3. Vì sao hủy 2 làm khả dụng tăng mà vật lý không tăng?
4. Vì sao nhận trả 1 làm vật lý tăng trước, còn khả dụng chỉ tăng sau kiểm tra đạt?
5. Vì sao toàn mạng cuối ca còn khả dụng 7 nhưng khách muốn lấy đủ 7 từ một kho vẫn chưa được cam kết?
6. Vì sao thu ròng 750.000 không thể dùng để suy số hàng trong kho?

<details>
<summary>Đáp án gợi ý câu hỏi tự kiểm tra 1–6</summary>

1. Vật lý 32 còn gồm 5 chiếc không được bán, 13 chiếc giữ cũ và 3 chiếc dự phòng. Các lớp không trùng trong giả định ca nên chỉ còn `32 − 5 − 13 − 3 = 11` mở cho mua mới; lấy vật lý làm khả dụng sẽ hứa vào phần đã bị loại.
2. Chốt quyền 7 đã làm khả dụng giảm từ 11 xuống 4. Khi xuất 5, vật lý và phần giữ chưa xuất cùng giảm 5 trong bản số nhất quán, nên không trừ cùng nghĩa vụ thêm lần nữa. Để nguyên R trong khi giảm P sẽ tạo thiếu giả.
3. Hai chiếc bị hủy chưa từng rời kho, vì vậy P không có căn cứ tăng. Chỉ quyền chưa xuất tại B được giải phóng 2, làm A_B từ 2 thành 4; một khoản hoàn thành công sau đó không giải phóng lần thứ hai.
4. Chứng từ nhận trả chứng minh một chiếc đã có mặt tại B, nhưng chưa chứng minh chất lượng được bán. Lúc nhận, P và U cùng tăng nên E không đổi; kết quả kiểm tra đạt mới giảm U và tăng E, không tăng P lần nữa.
5. Số 7 gồm 2 tại A và 5 tại B, không kho nào riêng lẻ đủ 7. Nó chỉ tạo phương án lấy 7 khi khách chấp nhận chia nguồn và quyền được chốt còn hiệu lực; không được tự chia trái yêu cầu hay dùng dự phòng để biến số tổng thành một kho đủ hàng.
6. Thu ròng phản ánh 4 chiếc khách giữ theo giá chốt cùng phí giao, không phản ánh hàng hỏng, dự phòng hay các đơn khác trong hai kho. Vật lý cuối phải đối chiếu `32 − 5 + 1 = 28`; phép tính tiền không thay được chứng từ xuất, nhận và chất lượng.

</details>

Nếu câu trả lời chỉ là “theo hệ thống” mà không chỉ được cột, chứng từ hoặc điều kiện, bản đặc tả chưa đủ để người khác triển khai nhất quán. Nếu phải thêm một số điều chỉnh không có nguồn chỉ để ép tổng đúng, cần tìm lại sai khác hạt dữ liệu, kỳ dữ liệu hoặc cách đếm quyền.

## Checklist nghiệm thu

- [ ] Xác nhận cùng AO-BL-M, đơn vị chiếc, phạm vi sở hữu và kỳ dữ liệu trước khi cộng hai kho.
- [ ] Chứng minh KHO-A và KHO-B là hai nguồn độc lập, không cộng thêm các tên kho ảo của cùng nguồn.
- [ ] Ghi rõ P là số gộp; U, F, T và S không trùng nhau và chưa bị trừ sẵn trong số nguồn.
- [ ] Tính lại M0 ra A = 5 và B = 6, đồng thời giữ số dư N và cảnh báo khi một nguồn âm.
- [ ] Kiểm từng phần cấp phát A × 3, B × 4 tại điểm chốt và có căn cứ khách đồng ý giao tách.
- [ ] Đối chiếu H-2110 bằng tổng hai phần con 7, không trừ cả cha và con; gửi lại không tạo quyền mới.
- [ ] Chứng minh xuất làm P và R chưa xuất cùng giảm, không làm khả dụng bị trừ lần thứ hai.
- [ ] Hủy đúng B × 2 chưa xuất chỉ giải phóng R một lần; không cộng P và không xử lý trùng nghĩa vụ hoàn.
- [ ] Ghi chiếc trả nguồn G-A vào kho thực nhận B, giữ giao lịch sử 5 và nhận trả 1 tách riêng.
- [ ] Lúc nhận trả tăng cả P và U; chỉ kết quả kiểm tra đạt mới mở bán, kể cả khi thông báo gửi lại.
- [ ] Đối chiếu cuối ca chính P = 28, U = 5, R = 13, S = 3, khả dụng A/B = 2/5; nhánh hỏng có kết quả riêng.
- [ ] Đối chiếu hoàn 540.000 và thu ròng 750.000 từ phân bổ gốc; không lấy trạng thái tiền thay bằng chứng biến động hàng.

## 11. Kết luận của bài thực hành

Cùng mã hàng ở hai kho chỉ cộng được khi đó là hai nguồn không trùng và có cùng ý nghĩa dữ liệu. **Tính từng kho trước, kiểm tra phương án nhận đơn sau, rồi theo dõi riêng vật lý, chất lượng và quyền qua từng nghiệp vụ.** Phép cộng toàn mạng là kết quả tổng hợp, không thay thế bằng chứng cấp phát ở từng nguồn.

Với ca O-2110, bản bàn giao cuối là: vật lý A/B bằng 15/13; không được bán bằng 3/2; giữ cũ bằng 8/5; dự phòng bằng 2/1; khả dụng bằng 2/5, tổng 7. Đơn đã chấp nhận 7, hủy 2, giao lịch sử 5, nhận trả 1 và khách giữ 4. Thu 1.290.000, hoàn thành công 540.000, còn ròng 750.000. Mỗi số có phạm vi riêng và đều có đường truy về chứng từ.

Đó là tiêu chuẩn hữu ích cho một bài tính tồn: không chỉ ra được con số, mà chứng minh được vì sao có thể bán lượng ấy, vì sao chưa thể bán phần còn lại, và điều gì không được thay đổi khi cùng yêu cầu hoặc thông báo xuất hiện lần nữa.

## Tài liệu tham khảo

Các tài liệu sau dùng để đối chiếu khái niệm và câu hỏi khảo sát hệ thống thật. Công thức P/U/F/T/S, quyền nhận trả khác kho và chính sách tiền trong ca vẫn là giả định đã chốt của bài, không phải mặc định chung của các nền tảng.

1. [Shopify Help Center — How inventory states work](https://help.shopify.com/en/manual/inventory-and-locations/fundamentals/inventory-states): Tra cách phân biệt on hand, available, committed, unavailable và incoming để kiểm tra ý nghĩa số nguồn trước khi tính.
2. [Adobe Commerce — Stocks and sources](https://experienceleague.adobe.com/en/docs/commerce-admin/inventory/basics/sources-stocks): Tra quan hệ nguồn theo địa điểm với stock và salable quantity; dùng để phát hiện cộng nhầm nguồn vật lý với góc nhìn bán hàng.
3. [Microsoft Learn — Inventory on-hand list](https://learn.microsoft.com/en-us/dynamics365/supply-chain/inventory/inventory-on-hand-list): Tra các chỉ tiêu physical inventory, physical reserved, available physical và chiều kho để đối chiếu từng nguồn, không chỉ số tổng.
