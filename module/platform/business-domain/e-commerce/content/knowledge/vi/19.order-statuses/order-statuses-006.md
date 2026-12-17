# Xác định trạng thái tổng đơn khi các dòng đang ở những giai đoạn khác nhau

> **Trọng tâm bài học:** Tổng hợp trạng thái đầu đơn từ mọi dòng và phần số lượng để trình bày đúng phần đã giao, đang chờ, đã hủy và nghĩa vụ tiền còn mở. **Nguyên tắc cốt lõi:** Kiểm chứng bằng chứng và bất biến ở từng phần trước khi chọn nhãn; trạng thái tổng không được thay thế lịch sử dòng hoặc che việc cần xử lý.

## Mục tiêu học tập

- Xác định phạm vi và trục trạng thái phù hợp với câu hỏi của khách, kho, thanh toán và hậu mãi.
- Tính các lượng chấp nhận, hủy, giao, đang giao và chưa bàn giao mà không đếm kép từng phần nguồn.
- Thiết kế bảng quyết định nhãn đầu đơn, điều kiện kết thúc và thông điệp chi tiết có thể truy ngược.
- Đối chiếu tiền hoàn theo dòng và phân bổ đã chốt, tách nghĩa vụ khỏi kết quả tiền thực tế.
- Đặc tả kết quả khi có hủy cạnh tranh bàn giao, sự kiện lặp, đến muộn hoặc dữ liệu tổng hợp chưa nhất quán.

## 1. Trạng thái tổng đơn là câu trả lời được tổng hợp, không phải sự thật thay thế các dòng

Một đơn có ba dòng hàng: áo đã giao một phần, bình đã giao hết phần còn hiệu lực sau khi hủy một chiếc, còn túi chưa bắt đầu chuẩn bị. Nếu đầu đơn chỉ hiện **Đang xử lý**, khách không biết món nào sắp tới, còn vận hành dễ bỏ sót phần đang chờ. Nếu lấy dòng tiến xa nhất để hiện **Đã giao**, đơn lại bị đóng quá sớm.

Bài toán không phải tìm một nhãn đủ sức chứa mọi tình huống. Bài toán là xác định **đang tổng hợp khía cạnh nào, từ bằng chứng nào, trên phần nghĩa vụ nào**, rồi trình bày kết quả sao cho không làm mất phần việc còn lại.

Một cách nhìn hữu ích là:

```text
Sự thật của dòng và phần số lượng
    → các chỉ tiêu tổng hợp có điều kiện
    → nhãn tóm tắt cho đúng đối tượng xem
    → liên kết đến phần việc và ngoại lệ còn mở
```

Trạng thái đầu đơn là một bản chiếu phục vụ sử dụng. Nó không được sửa ngược lịch sử dòng hàng chỉ để làm cho màn hình có một nhãn đẹp. Khách cần biết hàng nào đã nhận và hàng nào còn chờ; kho cần biết phần nào được phép xuất; kế toán cần biết khoản thu, nghĩa vụ hoàn và kết quả hoàn. Ba câu hỏi đó không nhất thiết có cùng câu trả lời.

Bài này tập trung vào tổng hợp khi các dòng hoặc các phần của cùng một dòng tiến triển khác nhau. Các tên trạng thái và chính sách trong ví dụ là quy ước của tình huống học tập, không phải bộ trạng thái bắt buộc cho mọi nền tảng.

## 2. Chốt phạm vi trước khi đặt quy tắc tổng hợp

### 2.1. Tổng hợp cho một đơn hay cho một phần của đơn?

Một mã đơn có thể chứa nhiều kho, nhiều người bán, nhiều nhóm giao và nhiều lần thử giao. Cần phân biệt phạm vi của từng bản tổng hợp.

| Phạm vi | Câu hỏi cần trả lời | Không được suy rộng thành |
| :--- | :--- | :--- |
| Dòng đơn | Ba chiếc áo của dòng L1 đang ở những phần nào? | Tình trạng mọi dòng khác |
| Nhóm giao | Kiện F1 đã được giao thành công chưa? | Toàn đơn đã giao đủ |
| Phần thực hiện của người bán | Người bán S1 còn nghĩa vụ giao gì? | Người bán S2 đã hoàn tất |
| Toàn đơn | Tổng phần còn phải giao và các nghĩa vụ liên quan là gì? | Một nhãn xóa mọi chi tiết |
| Hồ sơ hậu mãi | Yêu cầu trả R1 và khoản hoàn liên quan đã giải quyết xong chưa? | Lịch sử giao hàng bị đảo ngược |

Không mặc định một dòng bằng một kiện. Một dòng có thể tách thành nhiều phần thực hiện; một kiện có thể chứa phần số lượng của nhiều dòng.

### 2.2. Tổng hợp theo trục nào?

Nên giữ ít nhất bốn góc nhìn riêng, ngay cả khi giao diện cuối cùng chỉ chọn một nhãn chính.

| Trục | Đầu vào chính | Ví dụ kết quả |
| :--- | :--- | :--- |
| Thương mại | Cam kết được chấp nhận, lượng hủy có hiệu lực, phần nghĩa vụ còn tồn tại | Đã xác nhận, hủy toàn bộ, kết thúc cam kết gốc |
| Thanh toán | Nghĩa vụ phải trả, các khoản thu thành công, quyền hoàn, giao dịch hoàn | Đã thu, còn phải thu, đang hoàn, hoàn thất bại |
| Thực hiện | Phần lượng chưa bàn giao, đang giao, giao thành công và ngoại lệ thực hiện | Chưa giao, đang giao một phần, đã giao đủ phần có hiệu lực |
| Hậu mãi | Quyền trả, hàng nhận lại, quyết định xử lý, các nghĩa vụ của hồ sơ | Có yêu cầu trả, đang kiểm tra, còn phải hoàn |

Ví dụ, **Đã giao đủ** không chứng minh **Đã thu đủ** với đơn thu hộ. Ngược lại, tiền đã thu đủ không làm một kiện chưa xuất kho trở thành đã giao.

### 2.3. Quy tắc đóng có thể khác quy tắc đã giao đủ

Cửa hàng cần chọn và công bố rõ điều kiện của nhãn **Hoàn tất đơn**. Có nơi kết thúc phần mua bán gốc ngay khi mọi phần hàng đã có kết quả cuối và xử lý tiền liên quan đạt cửa đã định. Có nơi còn chờ bước xác nhận khác.

Đặc tả phải nêu điều kiện có thể kiểm chứng, không viết “hoàn tất khi xử lý xong”. Trong bài này:

- **Đã giao đủ phần có hiệu lực**: không còn phần phải thực hiện của cam kết gốc, và có ít nhất một phần giao thành công.
- **Hủy toàn bộ**: mọi phần cam kết được hủy hợp lệ, không có phần đã giao thành công thuộc cam kết đó.
- **Kết thúc cam kết gốc**: phần thực hiện gốc đã có kết quả cuối, không còn nghĩa vụ thu/hoàn gắn với việc hủy đang chờ theo chính sách ca.
- Quyền hậu mãi vẫn tồn tại sau mốc kết thúc cam kết gốc. Một yêu cầu trả mới mở hồ sơ hậu mãi, không biến lịch sử thành “chưa giao”.

Đây là lựa chọn chính sách của ca, không phải kết luận rút ra tự động từ tên trạng thái.

## 3. Chọn hạt dữ liệu đủ nhỏ để không làm mất phần đang chờ

### 3.1. Không tổng hợp từ một trạng thái duy nhất ở mỗi dòng

Giả sử L1 có ba chiếc: hai đã giao, một còn ở kho. Gán `line_status = DELIVERED` rồi tổng hợp đầu đơn sẽ làm mất chiếc còn lại. Gán `line_status = PROCESSING` thì lại che hai chiếc khách đã nhận.

Đầu vào nên giữ các phần số lượng hoặc các phân bổ thực hiện. Mỗi phần phải liên kết về dòng gốc, số lượng, nhóm giao và căn cứ trạng thái hiệu lực.

| Đối tượng | Dữ liệu tối thiểu có ý nghĩa |
| :--- | :--- |
| Dòng đã chấp nhận | Mã dòng, lượng chấp nhận, đơn vị đo, giá và phân bổ quyền lợi đã chốt |
| Phần số lượng | Mã hoặc phạm vi nhận diện, dòng nguồn, lượng, trạng thái thực hiện hiệu lực |
| Phần hủy | Dòng/phần nguồn, lượng hủy được chấp thuận, quyết định và thời điểm hiệu lực |
| Phân bổ giao | Phần nguồn, nhóm giao, lượng bàn giao, lượng giao có bằng chứng |
| Ngoại lệ | Phạm vi ảnh hưởng, vấn đề chưa giải quyết, người chịu trách nhiệm và bước tiếp theo |
| Liên kết tiền | Căn cứ nghĩa vụ, khoản thu, quyền hoàn, giao dịch hoàn và số tiền tương ứng |

Mã phần số lượng có thể là phân bổ logic, không nhất thiết là số sê-ri vật lý của từng món. Với hàng đồng nhất, phải có quy tắc phân bổ và chứng từ đủ để không dùng cùng một quyền số lượng hai lần.

### 3.2. Tách số lượng đang ở một giai đoạn khỏi số lượng lũy kế

Trong mô hình đơn giản của bài, mỗi phần số lượng chấp nhận đang thuộc đúng một nhóm thực hiện gốc:

- `C`: đã hủy hợp lệ trước khi thực hiện xong.
- `D`: đã giao thành công theo bằng chứng được chấp nhận.
- `R`: đã bàn giao và chưa giao thành công, nghĩa vụ vẫn còn mở.
- `P`: chưa bàn giao, còn nghĩa vụ thực hiện.

Khi đó, với từng dòng `i`:

```text
Q_chap_nhan[i] = C[i] + D[i] + R[i] + P[i]
Q_con_nghia_vu_thuc_hien[i] = R[i] + P[i]
Q_khong_huy[i] = Q_chap_nhan[i] - C[i]
```

Các nhóm trên là **phần lượng hiệu lực hiện tại**, không phải tổng số lần thao tác. Chẳng hạn `R` không phải số lượt quét “đang giao”.

Nếu mô hình thực tế có thêm kết quả cuối như mất hàng đã được giải quyết bằng chấm dứt nghĩa vụ, phải định nghĩa nhóm đó riêng và bổ sung vào phương trình. Không nhét vào `C` hoặc `D` nếu ý nghĩa không đúng.

Các số lũy kế như **tổng lượng từng bàn giao**, **tổng lượng từng giao thành công**, **tổng lượng nhận trả** phục vụ lịch sử và không được đem cộng vào cùng phương trình các nhóm loại trừ nhau. Một món đã giao rồi nhận trả vẫn từng được giao; hàng nhận trả không làm `D` lịch sử giảm đi.

### 3.3. Không cộng những đại lượng không cùng nghĩa

Tổng “6 sản phẩm” chỉ có ích khi ca quy ước các lượng đều tính theo chiếc. Nếu đơn gồm 2 kg gạo, 1 chai và một gói dịch vụ, không cộng thành 4 đơn vị rồi dùng làm phần trăm tiến độ.

Có thể tổng hợp theo:

- Số dòng đã hết nghĩa vụ và số dòng còn mở.
- Số nhóm giao theo trạng thái, kèm lượng đúng đơn vị ở chi tiết.
- Từng loại đơn vị đo có ý nghĩa.
- Số phần công việc hoặc mốc phục vụ, nếu chính sách đã định nghĩa rõ.

“Tỷ lệ 80%” phải trả lời được mẫu số là số chiếc, số dòng, giá trị hàng hay số công việc. Một chỉ báo không rõ mẫu số dễ tạo cảm giác chắc chắn sai.

## 4. Tính các chỉ tiêu trước, rồi mới chọn nhãn

Một bản tổng hợp đáng tin thường chứa nhiều dữ kiện hơn nhãn hiện trên màn hình.

```mermaid
flowchart TD
    S["Mọi dòng và phần cam kết của phiên bản đang hiệu lực"] --> V{"Đủ bằng chứng, đúng phạm vi và bảo toàn từng dòng?"}
    V -- Không --> X["Giữ kết quả đã xác minh và mở ngoại lệ theo phần nguồn"]
    V -- Có --> Q["Tính C, D, R, P theo đúng đơn vị đo"]
    Q --> F["Chọn nhãn tiến độ theo bảng quyết định"]
    S --> M["Đối chiếu thu, quyền hoàn và giao dịch tiền"]
    S --> A["Giữ hồ sơ hậu mãi và lịch sử giao riêng"]
    F --> G{"Cửa kết thúc cam kết gốc đã đạt?"}
    M --> G
    G --> U["Hiển thị nhãn, số chi tiết và việc còn mở"]
    A --> U
    X --> U
```

Sơ đồ không cho phép nhãn thực hiện tự kết luận tiền. Khi một nhánh chưa đủ bằng chứng, bản tổng hợp vẫn giữ phần đã xác minh và phạm vi cần xử lý; nó không biến mọi dòng thành thất bại hoặc tự phát lệnh từ một nhãn cũ.

### 4.1. Bộ chỉ tiêu thực hiện tối thiểu

Với đơn gồm các dòng cùng tính theo chiếc, có thể xác định:

```text
Q = tổng lượng đã chấp nhận
C = tổng lượng hủy hợp lệ
D = tổng lượng giao thành công
R = tổng lượng đang bàn giao/giao còn mở
P = tổng lượng chưa bàn giao còn mở
O = R + P
```

Sau khi kiểm tra từng dòng và quan hệ phân bổ:

| Điều kiện | Sự thật có thể kết luận |
| :--- | :--- |
| `D = 0`, `R = 0`, `P > 0` | Chưa có phần giao thành công hoặc đang bàn giao; còn phải chuẩn bị/thực hiện |
| `D = 0`, `R > 0` | Có phần đang giao, chưa có phần xác nhận giao thành công |
| `D > 0`, `O > 0` | Đã giao một phần và còn nghĩa vụ thực hiện |
| `D > 0`, `O = 0`, `Q = C + D` | Đã giao đủ phần không hủy trong mô hình ca |
| `C = Q`, `D = 0`, `O = 0`, `Q > 0` | Hủy toàn bộ phần cam kết được chấp nhận |
| Có vi phạm bất biến hoặc dữ liệu thiếu quyết định | Chưa đủ căn cứ tổng hợp sạch, cần ngoại lệ/đối soát |

Không dùng một phép tổng đầu đơn để che sai lệch ở dòng: thừa một đơn vị ở L1 không bù cho thiếu một đơn vị ở L2. Bất biến phải đúng ở hạt dữ liệu trước khi cộng lên.

Với `Q = 0`, không áp dụng điều kiện hủy toàn bộ theo kiểu `C = Q = 0`. Đó có thể là đơn nháp, đơn không hợp lệ hoặc một loại giao dịch khác; cần nhánh riêng thay vì báo “hủy thành công”.

### 4.2. Trạng thái giao hàng không đủ để suy tổng thể tiền

Các đại lượng tiền phải có căn cứ riêng:

- Tổng giá trị đã cam kết tại từng phiên bản có hiệu lực.
- Tổng đã thu thành công, không tính lần ủy quyền hoặc lần thử thất bại như tiền đã thu.
- Nghĩa vụ hoàn đã duyệt theo hủy/trả hoặc điều chỉnh.
- Khoản hoàn đang xử lý và khoản hoàn đã thành công.
- Phần phải thu hoặc phải hoàn còn lại theo chính sách.

Không lấy `D/Q` nhân tiền để suy số đã thu hoặc cần hoàn. Các dòng có giá khác nhau, có ưu đãi phân bổ và phí không tỷ lệ với số lượng.

Tiền hoàn của một phần phải dựa trên lượng, dòng và phân bổ đã chốt của chính phần ấy. Trạng thái **Hủy một phần** không xác định được một con số tiền hoàn duy nhất.

### 4.3. Ngoại lệ là một lớp thông tin, không phải phép xóa trạng thái

Nếu có một kiện lỗi địa chỉ trong khi hai kiện khác đã giao, thông tin đúng có thể là:

> Đã giao một phần · 1 kiện cần xử lý địa chỉ.

Không đổi cả đơn thành **Thất bại** nếu phần còn lại vẫn có kết quả hợp lệ. Cũng không giấu ngoại lệ bằng nhãn **Đang giao**.

Nên giữ hai cấu phần:

```text
Tiến độ thực hiện: đã giao một phần
Mức cần chú ý: có ngoại lệ đang mở
Phạm vi ngoại lệ: kiện F2, dòng L1, 1 chiếc
Bước tiếp theo: xác minh địa chỉ theo quyền và mốc còn được thay đổi
```

Từ đó giao diện có thể chọn một nhãn chính, một cảnh báo và một hành động cụ thể mà không bóp méo dữ liệu.

## 5. Quy tắc chọn nhãn phải có thứ tự, nhưng không được lấy thứ tự làm chân lý nghiệp vụ

### 5.1. Vì sao “lấy trạng thái cao nhất” không đúng?

Các trạng thái không tạo thành một thang tuyến tính chung:

- **Đã giao** của L1 không “cao hơn” **Đang hoàn tiền** của L2.
- **Hủy** không luôn là thấp nhất hoặc cao nhất; nó là kết quả khác nhánh.
- **Có yêu cầu trả** là một luồng sau giao, không phải bước lùi về trước xuất kho.
- **Cần can thiệp** nói về ngoại lệ, không trực tiếp nói về phần lượng đã giao.

Chỉ dùng thứ tự khi đang chọn cách trình bày trong cùng một mục tiêu và đã xác định rõ ưu tiên. Không so sánh các nhãn khác trục bằng một mã số.

### 5.2. Một bảng quyết định cho tiến độ thực hiện

Bảng sau áp dụng sau bước kiểm tra dữ liệu, trên mô hình lượng của bài. Cột điều kiện được xét từ trên xuống, nhưng ngoại lệ vẫn được hiển thị đồng thời.

| Ưu tiên xét | Điều kiện | Nhãn tiến độ | Chi tiết không được bỏ |
| :--- | :--- | :--- | :--- |
| 1 | Không đủ căn cứ hoặc vi phạm lượng/phạm vi | Chưa xác định sạch | Phạm vi mâu thuẫn, không phát lệnh theo suy đoán |
| 2 | `Q > 0`, `C = Q`, `D = 0`, `O = 0` | Hủy toàn bộ | Tiền hoàn có thể vẫn đang xử lý |
| 3 | `D > 0`, `O = 0`, mọi phần không hủy đã giao | Đã giao đủ phần có hiệu lực | Số hủy và hậu mãi vẫn còn lịch sử |
| 4 | `D > 0`, `O > 0` | Đã giao một phần | Bao nhiêu đang giao, bao nhiêu chưa bàn giao |
| 5 | `D = 0`, `R > 0` | Đang giao | Có thể còn phần chưa bàn giao |
| 6 | `D = 0`, `R = 0`, `P > 0` | Chưa giao | Phân biệt đang chuẩn bị với chờ điều kiện ở chi tiết |
| Nhánh riêng | Chưa có cam kết hợp lệ hoặc loại hàng ngoài mô hình | Theo trạng thái loại giao dịch | Không áp dụng máy móc bảng hàng vật lý |

Nhánh 3 cần kiểm tra đủ mọi dòng, không chỉ một tổng lượng đầu đơn. Với sản phẩm số, giao tại cửa hàng hoặc dịch vụ, phải định nghĩa bằng chứng thực hiện tương ứng thay vì giả vờ có kiện vận chuyển.

### 5.3. Nhãn chính cho khách và nhãn vận hành có thể khác nhau

Với cùng một bản tổng hợp:

| Người xem | Nhãn chính có thể phù hợp | Thông tin phụ cần giữ |
| :--- | :--- | :--- |
| Khách mua | Đã giao một phần | 3 chiếc đã nhận; 1 đang giao; 1 còn chuẩn bị; 1 đã hủy |
| Nhân viên điều phối | Còn 2 chiếc phải thực hiện | Nhóm đang giao và nhóm chờ kho, cùng ngoại lệ |
| Nhân viên thanh toán | Đang hoàn 135.000 đồng | Nguồn thu, quyền hoàn và trạng thái kết quả |
| Nhân viên hậu mãi | Chưa có hồ sơ hậu mãi | Không hiểu phần hủy trước giao là hàng đã nhận trả |

Không nhất thiết bắt mọi màn hình dùng cùng một chuỗi chữ. Điều cần thống nhất là căn cứ, thời điểm, phạm vi và ý nghĩa dữ liệu.

## 6. Ví dụ hoàn chỉnh: ba dòng, hai lần giao, hủy ở hai thời điểm rồi trả một món

### 6.1. Dữ kiện được chốt

Đơn `O-620` đã được cửa hàng chấp nhận. Mọi lượng trong ca đều tính theo chiếc. Giá đã gồm các khoản thuộc giá hàng của tình huống; không có cấu phần thuế bổ sung cần cộng riêng.

| Dòng | Mặt hàng | Lượng | Giá trước giảm | Giảm phân bổ đã chốt | Tiền hàng thực trả |
| :--- | :--- | ---: | ---: | ---: | ---: |
| L1 | Áo | 3 | 600.000 | 60.000 | 540.000 |
| L2 | Bình | 2 | 300.000 | 30.000 | 270.000 |
| L3 | Túi | 1 | 300.000 | 30.000 | 270.000 |
| Tổng | | 6 | 1.200.000 | 120.000 | 1.080.000 |

Phí giao cả đơn là 30.000 đồng. Một khoản thu `PAY-620` đã thành công 1.110.000 đồng.

Chính sách giả định của ca:

- Một áo thực trả 180.000 đồng; một bình 135.000 đồng; túi 270.000 đồng.
- Hủy hoặc trả một phần dùng phân bổ gốc, không xét lại điều kiện ưu đãi phần khách giữ.
- Phí giao 30.000 đồng được giữ một lần cho ca đã có giao thành công; các lần hủy/trả trong ví dụ không được hoàn phí này.
- Phần chưa bàn giao có thể yêu cầu hủy theo cửa quyết định đã định; gửi yêu cầu chưa được tính là hủy có hiệu lực.
- Kết thúc cam kết gốc chờ các nghĩa vụ hoàn phát sinh từ việc hủy của cam kết gốc được thực hiện thành công.
- Hồ sơ trả sau giao được quản lý riêng và vẫn mở nếu nghĩa vụ hoàn của nó chưa giải quyết.

Các giả định này làm cho bài có lời giải xác định. Một cửa hàng chọn chính sách khác phải điều chỉnh cả số tiền và cửa trạng thái tương ứng.

### 6.2. Mốc A: vừa chấp nhận đơn

| Dòng | P: chưa bàn giao | R: đang thực hiện giao | D: đã giao | C: đã hủy |
| :--- | ---: | ---: | ---: | ---: |
| L1 | 3 | 0 | 0 | 0 |
| L2 | 2 | 0 | 0 | 0 |
| L3 | 1 | 0 | 0 | 0 |
| Tổng | 6 | 0 | 0 | 0 |

Tiến độ thực hiện là **Chưa giao**. Trục thương mại là **Đã xác nhận**, trục tiền là **Đã thu 1.110.000 đồng**, chưa có hậu mãi. Dùng nhãn “đã thanh toán” thay cho nhãn thực hiện sẽ không trả lời được hàng còn ở đâu.

### 6.3. Mốc B: một bình hủy, ba món đã nhận, một áo đang giao

Khách được chấp thuận hủy một bình trước khi bàn giao. Quyết định `CAN-B1` hủy L2 × 1 có hiệu lực, phát sinh quyền hoàn 135.000 đồng. Lệnh hoàn `RF-B1` đang xử lý, chưa có kết quả thành công.

Kiện `F1` đã giao thành công L1 × 2 và L2 × 1. Kiện `F2` đang giao L1 × 1. L3 chưa bàn giao.

| Dòng | P | R | D | C | Lượng chấp nhận đối chiếu |
| :--- | ---: | ---: | ---: | ---: | ---: |
| L1 | 0 | 1 | 2 | 0 | 3 |
| L2 | 0 | 0 | 1 | 1 | 2 |
| L3 | 1 | 0 | 0 | 0 | 1 |
| Tổng | 1 | 1 | 3 | 1 | 6 |

Kết quả đúng:

- Thực hiện: **Đã giao một phần**, vì `D = 3 > 0` và `O = P + R = 2 > 0`.
- Chi tiết: ba chiếc đã giao, một chiếc đang giao, một chiếc chưa bàn giao, một chiếc đã hủy.
- Tiền: đã thu thành công 1.110.000 đồng; nghĩa vụ hoàn hủy 135.000 đồng; hoàn đang xử lý 135.000 đồng; hoàn thành công hiện bằng 0.
- Hậu mãi: chưa phát sinh hàng đã nhận rồi gửi trả. Không đánh dấu “đang trả hàng” chỉ vì có khoản hoàn từ hủy.

Nhãn **Đã giao** vì F1 thành công là sai. Nhãn **Hủy đơn** vì L2 có hủy cũng sai. Cả hai đều lấy một phần sự thật thay cho toàn bộ phạm vi.

### 6.4. Mốc C: áo còn lại đã giao, túi vẫn chờ

F2 giao thành công chiếc áo cuối. Khi đó `D = 4`, `P = 1`, `C = 1`, `R = 0`.

Đơn vẫn là **Đã giao một phần**, không phải **Hoàn tất**. Việc không còn kiện đang chạy không đồng nghĩa không còn nghĩa vụ. Túi chưa bàn giao vẫn là một phần cam kết còn mở.

Đây là lỗi tổng hợp thường gặp khi chỉ lấy danh sách kiện hiện có: nếu L3 chưa được tạo kiện, nó sẽ biến mất khỏi phép tổng. Đầu vào phải bắt đầu từ mọi phần cam kết được chấp nhận, rồi đối chiếu phân bổ thực hiện, không bắt đầu từ các kiện đã có mà quên phần chưa phân bổ.

### 6.5. Mốc D: túi được hủy, mọi phần không hủy đã giao

Khách được chấp thuận hủy L3 × 1 khi còn đủ điều kiện. Quyết định `CAN-T1` phát sinh quyền hoàn 270.000 đồng.

| Dòng | P | R | D | C |
| :--- | ---: | ---: | ---: | ---: |
| L1 | 0 | 0 | 3 | 0 |
| L2 | 0 | 0 | 1 | 1 |
| L3 | 0 | 0 | 0 | 1 |
| Tổng | 0 | 0 | 4 | 2 |

`Q = C + D = 2 + 4 = 6`, không còn nghĩa vụ thực hiện gốc. Nhãn tiến độ là **Đã giao đủ phần có hiệu lực**. Không nên nói “đã giao 6/6” vì thực tế chỉ giao bốn chiếc; hai chiếc còn lại được hủy hợp lệ.

Tổng nghĩa vụ hoàn do hủy là:

```text
135.000 + 270.000 = 405.000 đồng
```

Nếu hai khoản đang xử lý, đơn chưa qua cửa **Kết thúc cam kết gốc** theo chính sách ca, dù đã kết thúc phần giao hàng.

Sau khi cả hai hoàn thành công:

```text
Đã thu thành công = 1.110.000
Đã hoàn do hủy thành công = 405.000
Thu ròng sau hủy = 705.000
Tiền hàng giữ hiệu lực = 540.000 + 135.000 = 675.000
Tiền hàng 675.000 + phí 30.000 = 705.000
```

Bản tổng hợp lúc này có thể là:

> Đã kết thúc thực hiện · Đã giao 4 chiếc, hủy 2 chiếc · Đã hoàn 405.000 đồng do hủy.

Cần phân biệt cụm “kết thúc thực hiện” hiển thị ở đây với cửa “kết thúc cam kết gốc” đã được định nghĩa gồm điều kiện tiền. Nếu dùng cùng từ “hoàn tất” cho cả hai, sản phẩm phải có chú giải hoặc chọn lại tên để tránh xung đột.

### 6.6. Mốc E: khách trả một áo sau khi phần mua bán gốc đã kết thúc

Khách gửi trả một áo thuộc L1 đã giao trong F1. Hồ sơ `RET-A1` được nhận và duyệt hoàn 180.000 đồng theo chính sách. Khoản hoàn đang xử lý.

Điều không thay đổi:

- L1 từng được giao đủ ba chiếc.
- Toàn đơn từng giao bốn chiếc, hủy hai chiếc trước giao.
- Không phát sinh nghĩa vụ giao lại chỉ vì nhận trả một chiếc.

Điều phải bổ sung:

- Hậu mãi: một áo đang trong hồ sơ trả/hoàn.
- Tiền: có nghĩa vụ hoàn hậu mãi 180.000 đồng và khoản đang xử lý liên quan.
- Hàng hóa: lượng nhận trả, kết quả kiểm tra và lượng nhập bán lại được quản lý riêng; nhận trả không tự tăng tồn khả dụng.

Sau khi hoàn thành công:

```text
Tổng hoàn thành công = 405.000 + 180.000 = 585.000
Thu ròng cuối = 1.110.000 - 585.000 = 525.000
Hàng khách giữ = 2 áo × 180.000 + 1 bình × 135.000 = 495.000
Hàng khách giữ 495.000 + phí giữ lại 30.000 = 525.000
```

Nhãn phù hợp trong lúc chờ hoàn có thể là **Đã kết thúc thực hiện · Đang hoàn một phần sau trả hàng**. Không đổi thành **Đang giao một phần**, vì điều đó nói sai về nghĩa vụ giao.

### 6.7. Những quyết định thiết kế rút ra từ ca

1. **Tổng hợp từ mọi phần cam kết:** L3 phải xuất hiện dù chưa tạo kiện, nếu không đơn sẽ hoàn tất sớm ở mốc C.
2. **Giữ cả lượng gốc và lượng hủy:** nhờ đó giải thích được vì sao giao bốn chiếc là đủ phần có hiệu lực nhưng không phải giao sáu chiếc.
3. **Tách tiến độ giao khỏi nghĩa vụ tiền:** mốc D có thể giao xong nhưng còn chờ hoàn 405.000 đồng.
4. **Giữ lịch sử giao khi hậu mãi mở:** hồ sơ trả giải thích thêm một quyền hoàn, không xóa các bằng chứng F1/F2.
5. **Phân bổ tiền theo phần nguồn:** hoàn 135.000, 270.000 và 180.000 không suy từ tỷ lệ số dòng có trạng thái hủy/trả.

### 6.8. Bản bàn giao cuối và nhánh hoàn chưa giải quyết

Một bản tổng hợp cuối của chính O-620 phải bàn giao được các kết quả dưới đây, không chỉ một chuỗi “Hoàn tất”. Bảng áp dụng khi các khoản hoàn trong nhánh chính đều đã thành công:

| Thành phần | Kết quả phải giữ | Nguồn hoặc phép đối chiếu |
| :--- | :--- | :--- |
| Phạm vi cam kết | 6 chiếc đã chấp nhận, cùng chính sách giá và ưu đãi gốc | L1 × 3, L2 × 2, L3 × 1; không xóa L3 sau hủy |
| Tiến độ gốc | `C=2`, `D=4`, `R=0`, `P=0`; đã giao đủ phần có hiệu lực | F1 giao 3, F2 giao 1; CAN-B1 hủy 1 bình, CAN-T1 hủy 1 túi |
| Tiền hủy | Hoàn thành công 405.000 đồng | 135.000 từ bình và 270.000 từ túi; truy về PAY-620 |
| Cửa cam kết gốc | Đã đạt sau khi phần giao kết thúc và hoàn hủy thành công | Không suy cửa chỉ từ F2 đã giao |
| Hậu mãi | RET-A1 nhận trả 1 áo và giải quyết nghĩa vụ hoàn 180.000 đồng | Áo thuộc L1 trong F1, không giảm lịch sử giao 4 chiếc |
| Tổng tiền cuối | Thu 1.110.000, hoàn 585.000, ròng 525.000 đồng | Hàng khách giữ 495.000 + phí giữ lại 30.000 |
| Hành động kho | Không có nghĩa vụ giao lại từ việc trả; nhập bán lại tùy kết quả kiểm tra | Hồ sơ nhận trả và quyết định chất lượng riêng |

**Nhánh ngoại lệ độc lập:** nếu ở mốc D, RF-B1 đã thành công 135.000 đồng nhưng khoản hoàn túi 270.000 đồng thất bại cuối cùng đã xác minh, thì lượng vẫn là `C=2,D=4,R=0,P=0`. Tiến độ vẫn giao đủ phần có hiệu lực; nghĩa vụ hoàn còn lại là 270.000, thu ròng tiền thực tế lúc đó là 975.000 đồng và cửa kết thúc cam kết gốc chưa đạt. Màn hình cần nêu “Còn hoàn 270.000 đồng do hủy túi” cùng liên kết khoản thất bại và người xử lý, không ghi đã hoàn 405.000 hoặc cho kho xuất lại túi.

Trong nhánh này, chỉ lập lần thử thay thế sau khi đã xác minh kết quả cũ và kiểm tra chưa có khoản khác đang dùng cùng nghĩa vụ. Lần thử mới vẫn phục vụ quyền hoàn 270.000, không sinh quyền hoàn thứ hai. Khi kết quả thay thế thành công được nhận lặp, số hoàn do hủy cuối cùng vẫn là 405.000 đồng. Ca này kết thúc ở đối chiếu sau hủy; không cộng tiếp nhánh RET-A1 nếu chưa khai báo đã chuyển sang phần hậu mãi của kịch bản chính.

## 7. Những trường hợp biên làm lộ quy tắc tổng hợp sai

### 7.1. Tất cả dòng đã hết phần phải giao nhưng có khoản hoàn thất bại

Thực hiện có thể đã kết thúc, song nghĩa vụ tiền chưa được giải quyết. Giữ nhãn tiến độ cùng cảnh báo **Khoản hoàn cần xử lý**, liên kết đúng số tiền và nguồn.

Không đổi mọi dòng thành “đang xử lý” để giữ đơn mở. Cách đó làm sai tiến độ hàng hóa và có thể khiến kho xuất lại. Cũng không đóng nghĩa vụ chỉ vì đã có một lệnh hoàn từng được gửi đi.

### 7.2. Có dòng chưa được chấp nhận hoặc yêu cầu bổ sung đang chờ duyệt

Phải tách cam kết đã được chấp nhận khỏi đề nghị mới. Một yêu cầu thêm hàng chưa được chấp thuận không tự làm tăng mẫu số phải giao của phiên bản đang hiệu lực.

Ngược lại, khi đề nghị đã được chấp nhận và làm phát sinh nghĩa vụ mới, bản tổng hợp cần phản ánh đúng phiên bản đó. Lưu bằng chứng trước/sau giúp giải thích vì sao đơn có thêm phần phải thực hiện; không âm thầm sửa lịch sử của phiên bản đã kết thúc.

### 7.3. Hủy và bàn giao cạnh tranh cho cùng một đơn vị

Giả sử L3 × 1 vừa được kho bàn giao trong lúc khách yêu cầu hủy. Không được đồng thời tính một chiếc vào `C` và `R`.

Quy tắc cần xác định:

- Sự kiện hoặc quyết định nào chốt quyền tác động.
- Điều kiện được kiểm tra lại tại thời điểm quyết định có hiệu lực.
- Kết quả trả về cho thao tác thua cạnh tranh.
- Cách xử lý nếu bằng chứng thực tế từ đối tác mâu thuẫn với quyết định đã lưu.

Nếu hủy thắng hợp lệ, không phát lệnh bàn giao từ dữ liệu cũ. Nếu bàn giao thắng, yêu cầu hủy trước giao không tự có hiệu lực; xử lý theo nhánh chặn/thu hồi hoặc hậu mãi được chính sách cho phép. Mâu thuẫn thực tế cần đối soát, không ép tổng bằng cách xóa một chứng từ.

### 7.4. Nhiều người mua sản phẩm cuối

Nhãn đầu đơn **Đã xác nhận** phải dựa trên quyết định chấp nhận và giữ hàng hợp lệ, không dựa trên việc khách đã bấm đặt. Khi hai yêu cầu tranh một đơn vị cuối, tổng hợp của đơn không giữ được hàng không được hiển thị như có một phần chắc chắn đang chuẩn bị.

Nếu tiền đến muộn ở đơn không được chấp nhận, đó là ngoại lệ tiền cần xử lý theo chính sách. Nó không tạo thêm hàng, không biến đơn thua thành đơn giữ được hàng và không được tính chung vào `Q` của đơn thắng.

### 7.5. Giao thất bại rồi giao lại

Một lần thử thất bại không nhất thiết chấm dứt nghĩa vụ giao. Phần lượng có thể vẫn ở nhóm `R` nếu đang trong luồng giao lại hợp lệ. Phải giữ lần thử và kết quả cuối riêng.

Không cộng hai lần bàn giao của cùng một phần thành hai chiếc. Khi chuyển sang một nhánh chấm dứt nghĩa vụ, phải có quyết định hợp lệ xác định tác động hàng và tiền; không tự kết luận từ một mã vận chuyển thất bại đơn lẻ.

### 7.6. Đơn thu hộ đã giao nhưng tiền chưa được xác nhận

Một bằng chứng giao thành công chứng minh kết quả hàng hóa. Nó không luôn là bằng chứng thu hộ đã được xác nhận theo quy trình tiền.

Nếu cửa hoàn tất của cửa hàng yêu cầu xác nhận thu hộ, giữ trục tiền chưa đạt và phần việc đối soát. Không tạo “khoản hoàn” cho phần chưa từng thu chỉ để làm số đầu đơn cân bằng.

### 7.7. Đơn có quà tặng hoặc dòng giá bằng không

Một quà tặng còn phải giao vẫn là một nghĩa vụ thực hiện nếu đã cam kết. Giá trị bằng không không làm nó biến mất khỏi mẫu số hàng hóa.

Khi hủy/trả các dòng liên quan đến điều kiện nhận quà, phải theo quy tắc ưu đãi đã chốt của ca. Không dùng một nhãn **Hoàn tất** để né câu hỏi quà cần giao, thu hồi hoặc được giữ lại.

### 7.8. Dòng bị xóa khỏi giao diện sau hủy

Ẩn dòng hủy trên một màn hình không được xóa nó khỏi lịch sử tổng hợp. Nếu chỉ tổng các dòng đang hiển thị, cùng một đơn có thể lúc thì “giao 4/6”, lúc “giao 4/4” mà không có giải thích.

Nên phân biệt rõ:

- Lượng ban đầu đã chấp nhận.
- Lượng hủy có hiệu lực.
- Lượng còn nghĩa vụ.
- Lượng đã giao.

Mẫu số hiển thị phải được đặt tên. Ví dụ **đã giao 4/4 chiếc không hủy**, kèm **2 chiếc đã hủy**, chính xác hơn một tỷ lệ trống nghĩa.

## 8. Sự kiện lặp, sự kiện cũ và tính nhất quán của bản tổng hợp

### 8.1. Một phần lượng không thay đổi chỉ vì nhận thêm thông báo

Tổng hợp phải dựa trên trạng thái hiệu lực và chứng từ duy nhất, không dựa trên số thông báo nhận được.

Ví dụ hai thông báo cho cùng kết quả F1 không làm `D` từ 3 thành 6. Khóa thông báo giúp nhận diện một lần gửi, nhưng có thể cần tham chiếu giao dịch/chứng từ nguồn để nhận ra hai thông báo khác mã vẫn nói về cùng một tác động nghiệp vụ.

Tương tự, khách gửi lại cùng yêu cầu hủy với cùng dữ liệu phải nhận lại kết quả liên quan, không tạo thêm một phần hủy hoặc một nghĩa vụ hoàn.

### 8.2. Không dùng thời điểm nhận cuối cùng để chọn trạng thái thật

Sau khi đã có bằng chứng giao thành công F2, một thông báo cũ “đang giao” đến muộn không được làm cả đơn lùi về trước. Cần dựa trên quan hệ sự kiện, phiên bản và quy tắc kết quả hợp lệ.

Tuy nhiên, một đính chính có căn cứ không giống một thông báo cũ lặp. Nếu đối tác xác nhận bằng chứng giao trước đó bị sai, cần luồng xác minh và điều chỉnh có vết kiểm tra. Quy tắc “không bao giờ lùi” tuyệt đối sẽ khiến hệ thống không sửa được sự thật sai.

### 8.3. Không trộn các thời điểm thành một bản tổng hợp giả

Nếu đọc `C` sau khi hủy nhưng đọc `P` trước khi hủy của cùng phần, hệ thống có thể tạm thấy tổng lượng vượt lượng chấp nhận. Đó không phải lý do đổi lượng gốc cho cân.

Đặc tả nên yêu cầu một bản tổng hợp nhất quán theo phiên bản hoặc mốc dữ liệu đủ rõ:

| Thông tin | Ý nghĩa |
| :--- | :--- |
| Phiên bản cam kết | Tập nghĩa vụ nào đang có hiệu lực |
| Mốc dữ liệu hoặc phiên bản tổng hợp | Những thay đổi nào đã được phản ánh |
| Thời điểm cập nhật | Giúp người xem đánh giá độ mới |
| Phần chưa xác minh | Không trình bày suy đoán thành kết quả cuối |
| Quan hệ chứng từ | Truy được lý do tổng thay đổi |

Có thể chấp nhận bản tổng hợp cập nhật chậm trong giới hạn sản phẩm quy định, nhưng màn hình phải không cam kết sai. Các thao tác có tác động như hủy, bàn giao hoặc hoàn vẫn phải kiểm tra lại điều kiện hiện tại, không chỉ tin nhãn đầu đơn đã hiển thị từ trước.

## 9. Hợp đồng đầu ra của bản tổng hợp

Một đặc tả tốt không dừng ở câu “thêm trạng thái giao một phần”. Nó mô tả đủ dữ liệu để nhiều màn hình dùng chung ý nghĩa.

Ví dụ dưới đây minh họa bản tổng hợp tại mốc B của O-620, không phải hợp đồng kỹ thuật bắt buộc:

```json
{
  "order_id": "O-620",
  "commitment_version": "v2",
  "scope": "accepted_order_commitment",
  "fulfillment": {
    "summary": "PARTIALLY_DELIVERED",
    "unit": "piece",
    "accepted_quantity": 6,
    "cancelled_quantity": 1,
    "delivered_quantity": 3,
    "in_delivery_quantity": 1,
    "not_handed_over_quantity": 1,
    "open_quantity": 2
  },
  "money": {
    "currency": "VND",
    "captured_success_amount": 1110000,
    "approved_cancellation_refund_amount": 135000,
    "pending_refund_amount": 135000,
    "succeeded_refund_amount": 0
  },
  "after_sales": {
    "open_return_case_count": 0
  },
  "original_commitment_closed": false,
  "display": {
    "primary_text": "Đã giao một phần",
    "supporting_text": "3 chiếc đã nhận; 1 đang giao; 1 chưa bàn giao; 1 đã hủy"
  }
}
```

Những điều phải đi kèm mẫu này:

- `pending_refund_amount` là tiền đang xử lý, không cộng với `succeeded_refund_amount` như cùng là tiền khách đã nhận.
- Mỗi số đầu đơn có thể mở ra đúng dòng, phần lượng, kiện hoặc chứng từ nguồn.
- `commitment_version` phải được định nghĩa trong mô hình nghiệp vụ, không chỉ thêm một chuỗi cho có.
- Mã nội bộ không phải từ ngữ bắt buộc hiển thị cho khách; thông điệp có thể khác nhưng không được thay ý nghĩa.
- Một số như `open_return_case_count` chưa mô tả đủ nghĩa vụ hậu mãi. Khi khác 0, phải có liên kết và trạng thái hồ sơ thực tế.
- Mẫu chỉ có loại hàng, đơn vị tiền và nhánh chính sách của ca. Không dùng nó làm chuẩn chung cho mọi đơn thương mại điện tử.

## 10. Tiêu chí nghiệm thu nên kiểm tra kết quả, không chỉ kiểm tra nhãn

Một tập tiêu chí có thể đối chiếu cho mô hình trên:

1. **Cho trước** L1 có hai chiếc đã giao và một chiếc chưa bàn giao, **khi** tổng hợp, **thì** L1 và đầu đơn vẫn giữ phần nghĩa vụ một chiếc; không coi cả dòng đã giao hết.
2. **Cho trước** mọi kiện hiện có đã giao nhưng L3 còn một chiếc chưa phân bổ kiện, **khi** tổng hợp, **thì** đơn chưa được kết luận giao đủ phần có hiệu lực.
3. **Cho trước** O-620 ở mốc B, **khi** mở trang đơn, **thì** tiến độ là giao một phần với `D=3`, `R=1`, `P=1`, `C=1`; tiền hoàn chờ 135.000 không được báo hoàn thành công.
4. **Cho trước** O-620 có `D=4`, `C=2`, không còn phần mở, **khi** tổng hợp thực hiện, **thì** hiển thị giao đủ phần không hủy, không báo giao sáu chiếc hoặc hủy toàn bộ.
5. **Cho trước** điều kiện giao đã đủ nhưng hoàn hủy 405.000 còn chờ, **khi** xét cửa kết thúc cam kết gốc của ca, **thì** cửa chưa đạt và có liên kết phần việc tiền.
6. **Cho trước** mọi hoàn hủy đã thành công, **khi** nhận lại thông báo cùng giao dịch, **thì** tổng hoàn không vượt 405.000 chỉ vì thông báo lặp.
7. **Cho trước** một áo đã giao được nhận trả, **khi** mở hồ sơ hậu mãi, **thì** lịch sử giao bốn chiếc toàn đơn được giữ; không tạo nghĩa vụ giao lại một áo.
8. **Cho trước** lệnh hoàn sau trả đang chờ, **khi** khách gửi lại cùng yêu cầu, **thì** không tạo thêm một quyền hoàn độc lập cho cùng áo.
9. **Cho trước** yêu cầu hủy và bàn giao cạnh tranh cùng một đơn vị, **khi** có kết quả hiệu lực, **thì** chỉ một nhánh được tính cho phần lượng đó; mâu thuẫn bằng chứng vào luồng đối soát.
10. **Cho trước** một thông báo đang giao cũ đến sau bằng chứng giao thành công, **khi** cập nhật, **thì** không làm lùi tiến độ từ dữ liệu cũ; đính chính có căn cứ có quy trình riêng.
11. **Cho trước** hai người mua tranh một đơn vị cuối, **khi** chỉ một giữ hàng hợp lệ thành công, **thì** không có hai đơn cùng tổng hợp phần ấy như hàng đã được cam kết chắc chắn.
12. **Cho trước** đơn thu hộ giao đủ nhưng chưa xác nhận thu theo cửa chính sách, **khi** xem toàn đơn, **thì** trục giao đủ và trục tiền chưa đạt tồn tại đồng thời; không tạo khoản thu hoặc hoàn giả.

Các ca kiểm thử phải xác minh cả số lượng, số tiền, nguồn và phần việc còn lại. Một nhãn đúng tình cờ trong khi số liệu sai không phải kết quả đạt.

## Lỗi thường gặp và cách sửa

| Cách làm | Hệ quả nhìn thấy | Hướng sửa |
| :--- | :--- | :--- |
| Lấy dòng tiến xa nhất làm trạng thái đơn | Một món giao xong làm đơn hoàn tất sớm | Tổng hợp mọi phần cam kết, giữ lượng còn mở |
| Lấy dòng chậm nhất làm nhãn duy nhất | Che phần khách đã nhận, không thấy ngoại lệ cụ thể | Hiển thị tiến độ kèm các phần lượng và việc còn lại |
| Chỉ tổng các kiện đã tồn tại | Quên dòng chưa được tạo kiện | Bắt đầu từ cam kết, đối chiếu mọi phần với phân bổ |
| Dùng số trạng thái lớn nhất | So sánh sai hủy, giao, thanh toán và trả hàng | Tách trục, chỉ định bảng quyết định theo mục đích |
| Cộng lượng hủy ở yêu cầu chưa duyệt | Giảm mẫu số trước khi có quyết định | Chỉ tính hủy có hiệu lực, giữ yêu cầu riêng |
| Giảm số đã giao khi nhận trả | Tạo nghĩa vụ giao lại và mất lịch sử | Giữ giao lịch sử, bổ sung lượng trả và hồ sơ hậu mãi |
| Nhân tỷ lệ giao với tổng tiền | Hoàn sai cho dòng giá khác hoặc ưu đãi khác | Dùng phân bổ tiền của đúng dòng/phần nguồn |
| Đếm thông báo thay vì tác động | Giao, hủy hoặc hoàn bị nhân đôi | Nhận diện chứng từ nguồn, áp dụng mỗi tác động một lần |
| Đặt “hoàn tất” mà không có cửa | Các màn hình kết thúc đơn không nhất quán | Định nghĩa rõ điều kiện hàng, tiền và ngoại lệ |
| Sửa các con số cho tổng bằng lượng gốc | Che sai lệch giữa dòng hoặc trộn phiên bản | Kiểm tra từng dòng và mốc dữ liệu, mở ngoại lệ |

## Bài thực hành

Các bài dưới đây độc lập, không cộng tiền hoặc số lượng của bài này sang bài khác. Hãy tự viết kết quả trước khi mở phần đối chiếu.

### Bài 1. Một dòng đã xong không làm cả đơn xong

Đơn A đã chấp nhận hai dòng cùng tính theo chiếc:

- L1 có 2 chiếc, đã giao thành công cả 2.
- L2 có 3 chiếc, trong đó 1 đã hủy hợp lệ, 1 đang giao, 1 chưa bàn giao.
- Tiền đã được thu đủ trước giao. Một khoản hoàn do hủy đang chờ; không có hàng nhận trả.

Yêu cầu:

1. Tính `Q`, `C`, `D`, `R`, `P`, `O` và kiểm tra bảo toàn.
2. Viết nhãn tiến độ cùng một câu chi tiết không làm mất phần mở.
3. Chỉ ra hai kết luận không được suy từ nhãn tiến độ.

<details>
<summary>Phần tự đối chiếu bài 1</summary>

`Q=5`, `C=1`, `D=2`, `R=1`, `P=1`, `O=2`. Tổng `1+2+1+1=5`, đúng lượng chấp nhận.

Nhãn là **Đã giao một phần**; chi tiết có thể ghi “2 chiếc đã nhận, 1 đang giao, 1 chưa bàn giao, 1 đã hủy”. Không kết luận tiền hoàn đã thành công, vì khoản đang chờ chưa phải tiền khách đã nhận. Không kết luận có hàng trả, vì hoàn từ hủy trước giao khác hồ sơ hậu mãi sau giao.

</details>

### Bài 2. Giao đủ phần còn hiệu lực nhưng chưa đủ điều kiện kết thúc

Đơn B gồm 2 áo thực trả 210.000 đồng/chiếc và 1 bình thực trả 160.000 đồng. Phí giao 20.000 đồng. Khoản thu trước giao đã thành công 600.000 đồng.

Một áo được hủy hợp lệ trước giao, hai món còn lại đã giao thành công. Chính sách ca giữ phí giao, không xét lại ưu đãi và chỉ kết thúc cam kết gốc khi hoàn hủy thành công. Khoản hoàn 210.000 đồng đang xử lý.

Yêu cầu:

1. Xác định tiến độ thực hiện và cửa kết thúc cam kết gốc.
2. Đối chiếu thu ròng khi hoàn thành công với hàng khách giữ và phí.
3. Nêu kết quả nếu thông báo hoàn thành công của cùng giao dịch xuất hiện hai lần.

<details>
<summary>Phần tự đối chiếu bài 2</summary>

Có `Q=3`, `C=1`, `D=2`, không còn phần phải thực hiện. Tiến độ là **Đã giao đủ phần có hiệu lực**, nhưng cửa kết thúc cam kết gốc chưa đạt khi khoản hoàn còn chờ.

Sau hoàn thành công, thu ròng là `600.000−210.000=390.000`, bằng một áo 210.000 cộng bình 160.000 cộng phí 20.000. Hai thông báo cùng giao dịch chỉ xác nhận một khoản hoàn 210.000; không trừ thêm lần hai. Trước kết quả thành công, số thu ròng tiền thực tế chưa được giảm như thể khách đã nhận khoản hoàn.

</details>

### Bài 3. Trả sau giao không làm lùi lịch sử giao

Đơn C đã giao thành công 4 chiếc, không có hủy. Mỗi chiếc thực trả 125.000 đồng; phí giao 25.000 đồng; đã thu thành công 525.000 đồng. Khách được duyệt trả 1 chiếc, hoàn tiền hàng theo phân bổ gốc, không hoàn phí. Hàng đã nhận về nhưng đang kiểm tra điều kiện nhập bán lại; lệnh hoàn 125.000 đồng chưa có kết quả cuối.

Yêu cầu:

1. Nêu trục thực hiện, trục hậu mãi và trục tiền phải thể hiện.
2. Có được giảm số giao thành công từ 4 xuống 3 không? Vì sao?
3. Tính thu ròng nếu hoàn thành công và nêu điều chưa thể kết luận về tồn khả dụng.

<details>
<summary>Phần tự đối chiếu bài 3</summary>

Thực hiện gốc đã giao đủ 4 chiếc. Hậu mãi có hồ sơ nhận trả 1 chiếc đang xử lý; tiền có nghĩa vụ hoàn 125.000 và khoản đang chờ kết quả. Không giảm số đã giao xuống 3, vì khách đã từng nhận 4; số khách giữ, số giao lịch sử và số nhận trả là các chỉ tiêu khác nhau.

Sau hoàn thành công, thu ròng `525.000−125.000=400.000`, bằng 3 chiếc khách giữ trị giá 375.000 cộng phí 25.000. Chưa thể kết luận tồn bán tăng một chiếc, vì việc nhận hàng về và việc đủ điều kiện nhập bán lại chưa đồng nhất.

</details>

### Bài 4. Cạnh tranh hủy và bàn giao

Đơn D có một dòng 2 chiếc, đơn giá thực trả 300.000 đồng/chiếc, không có phí. Khách đã trả 600.000 đồng. Một chiếc đã giao thành công; chiếc thứ hai đang ở kho. Khách gửi yêu cầu hủy chiếc thứ hai đúng lúc kho xác nhận bàn giao.

Có hai kết quả hợp lệ độc lập:

- Nhánh H: quyết định hủy thắng trước khi bàn giao có hiệu lực; không có bằng chứng bàn giao thực tế mâu thuẫn.
- Nhánh G: bàn giao thắng, yêu cầu hủy trước giao bị từ chối theo chính sách; chưa có quyết định hậu mãi hoặc chặn giao khác.

Yêu cầu:

1. Viết bộ `C,D,R,P` và nhãn tiến độ cho từng nhánh.
2. Xác định nghĩa vụ hoàn do hủy cho từng nhánh.
3. Viết ba tiêu chí nghiệm thu bảo vệ không đếm kép phần lượng, không hoàn trùng khi gửi lại và xử lý bằng chứng mâu thuẫn.

<details>
<summary>Phần tự đối chiếu bài 4</summary>

Nhánh H có `C=1,D=1,R=0,P=0`; đã giao đủ phần có hiệu lực, phát sinh nghĩa vụ hoàn hủy 300.000 đồng. Nếu cửa kết thúc của ca chờ hoàn thành công, cam kết chưa kết thúc khi hoàn còn chờ.

Nhánh G có `C=0,D=1,R=1,P=0`; đã giao một phần và còn một chiếc đang giao. Không có nghĩa vụ hoàn do hủy trước giao từ yêu cầu đã bị từ chối. Một quyền hoàn sau đó chỉ phát sinh theo quyết định hợp lệ của nhánh khác, không tự suy từ việc khách từng bấm hủy.

Ba tiêu chí mẫu:

- **Cho trước** hai thao tác cạnh tranh cùng phần chiếc thứ hai, **khi** chốt kết quả hiệu lực, **thì** chỉ nhánh H hoặc G được tính; không có cùng một chiếc vừa ở `C` vừa ở `R`.
- **Cho trước** nhánh H đã có quyền hoàn và lệnh đang xử lý, **khi** nhận lại cùng yêu cầu, **thì** không tạo quyền hoàn hoặc lệnh độc lập dùng thêm cùng hạn mức.
- **Cho trước** nhánh H được lưu nhưng có bằng chứng xác minh hàng thực tế đã bàn giao, **khi** phát hiện, **thì** mở ngoại lệ liên kết phần lượng và chứng từ; không tự xóa lịch sử hay sửa lượng gốc để ép cân.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao mọi kiện hiện có đã giao vẫn chưa đủ để khẳng định toàn đơn đã giao đủ?
2. Một dòng còn 1 chiếc chưa xử lý, dòng khác còn 1 kg chưa xử lý: có được cộng thành hai sản phẩm để tính tiến độ không? Cần thống nhất điều gì?
3. Khác biệt giữa “đã giao đủ phần có hiệu lực” và “đã kết thúc cam kết gốc” nằm ở đâu?
4. Vì sao cùng một dữ kiện có thể cho khách và nhân viên thanh toán hai nhãn chính khác nhau mà vẫn đúng?
5. Một thông báo giao cũ đến muộn khác một đính chính giao sai đã xác minh như thế nào?
6. Vì sao phép tổng đầu đơn đúng vẫn có thể che lỗi phân bổ, và phải kiểm tra ở đâu trước?

<details>
<summary>Đáp án gợi ý câu hỏi tự kiểm tra 1–6</summary>

1. Còn có thể có phần cam kết chưa được tạo kiện. Phải bắt đầu từ mọi dòng và phần chấp nhận, rồi đối chiếu phân bổ giao; chỉ duyệt các kiện đã tồn tại sẽ bỏ quên phần chưa phân bổ như L3 ở mốc C.
2. Không cộng số khác đơn vị thành một lượng sản phẩm. Cần chốt đơn vị và mẫu số có nghĩa, hoặc báo theo từng đơn vị, dòng hay nhóm công việc; nếu không, tỷ lệ tiến độ làm sai cảm nhận phần nghĩa vụ còn lại.
3. Nhãn đầu nói về kết quả hàng hóa trong mô hình ca. Cửa thứ hai còn xét nghĩa vụ tiền theo chính sách đã chọn, nên giao đủ phần không hủy vẫn có thể còn chờ hoàn hủy; hậu mãi phát sinh sau đó lại được giữ riêng.
4. Mục đích xem khác nhau: khách cần biết hàng còn ở đâu, người xử lý tiền cần biết khoản hoàn nào còn chờ. Hai nhãn được phép khác chữ nhưng phải dùng chung phạm vi, mốc dữ liệu và căn cứ, không để một màn hình nói khoản chờ đã thành công.
5. Thông báo cũ không mang sự thật mới nên không được làm lùi kết quả đã xác nhận. Đính chính là yêu cầu thay đổi sự thật có bằng chứng mới, phải qua xác minh, quyết định và vết kiểm tra thay vì bị bỏ tự động hoặc ghi đè âm thầm.
6. Một đơn vị bị tính thừa ở L1 có thể bù số thiếu ở L2 khi cộng đầu đơn. Vì vậy phải kiểm tra bảo toàn, phần nguồn và quan hệ phân bổ ở từng dòng hoặc phần lượng trước, sau đó mới tổng hợp các đại lượng cùng nghĩa.

</details>

## Checklist nghiệm thu

- [ ] Ghi rõ bản tổng hợp thuộc đơn, người bán hay nhóm giao và dùng phiên bản cam kết nào.
- [ ] Tính từ mọi phần đã chấp nhận, bao gồm cả dòng chưa tạo kiện và dòng bị ẩn sau hủy.
- [ ] Kiểm tra `Q=C+D+R+P` ở từng dòng trước khi cộng đầu đơn; không bù sai giữa hai dòng.
- [ ] Chỉ cộng các lượng cùng đơn vị đo; mọi tỷ lệ hiển thị đều có mẫu số được đặt tên.
- [ ] Bảng quyết định có nhánh dữ liệu thiếu, `Q=0`, hủy toàn bộ và giao đủ phần không hủy.
- [ ] Giữ được đồng thời nhãn tiến độ, lượng đang giao, lượng chưa bàn giao và ngoại lệ theo đúng phần nguồn.
- [ ] Tiền hủy hoặc trả dùng phân bổ đã chốt, không dùng tỷ lệ giao hay giá danh mục hiện tại để suy hoàn.
- [ ] Tách nghĩa vụ hoàn, giao dịch đang xử lý, thất bại và thành công; khoản chờ không làm giảm thu ròng như tiền đã hoàn.
- [ ] Cửa kết thúc cam kết gốc nêu rõ điều kiện hàng, tiền và việc còn mở; không suy từ tên “Hoàn tất”.
- [ ] Hậu mãi giữ lịch sử đã giao, không tự tạo nghĩa vụ giao lại hoặc nhập bán lại trước quyết định chất lượng.
- [ ] Gửi lại yêu cầu, thông báo lặp, đến muộn và cạnh tranh hủy–bàn giao không đếm kép lượng hoặc tiền.
- [ ] Bản tổng hợp ghi được độ mới, bằng chứng và phạm vi chưa xác minh; thao tác có tác động kiểm tra lại điều kiện hiện tại.

## 11. Bản bàn giao để đội sản phẩm dùng được

Khi đặc tả tổng hợp trạng thái đầu đơn, cần bàn giao được ít nhất:

- **Tập nghĩa vụ nguồn:** mọi dòng và phần số lượng đã được chấp nhận, gồm cả phần chưa có kiện.
- **Từ điển chỉ tiêu:** số nào là hiện tại, số nào lũy kế, đơn vị đo và phạm vi áp dụng.
- **Bất biến ở từng hạt:** lượng, phân bổ và trạng thái không được đếm kép hoặc thiếu phần.
- **Bảng quyết định:** điều kiện của từng nhãn, các nhánh loại giao dịch và thứ tự xét.
- **Các trục đồng thời:** hàng, tiền, thương mại và hậu mãi không bị ép thành một thang chung.
- **Cửa kết thúc:** điều kiện cụ thể, các nghĩa vụ còn mở và cách mở hồ sơ hậu mãi sau đó.
- **Quy tắc ngoại lệ:** phạm vi, bằng chứng, chủ thể xử lý và điều không được suy đoán.
- **Quy tắc cập nhật:** phiên bản, thông báo lặp, đến muộn và đính chính có căn cứ.
- **Cách trình bày:** nhãn chính, số lượng chi tiết, cảnh báo và liên kết đến việc tiếp theo.
- **Các ca đối chiếu:** từ dữ kiện nguồn đến lượng, tiền và thông điệp cuối, không chỉ ảnh một nhãn.

Trạng thái tổng đơn tốt không cố giấu sự phức tạp. Nó nén vừa đủ để người xem biết việc gì đã xong, việc gì còn chờ và vì sao, trong khi mọi kết luận vẫn truy ngược được về đúng dòng và phần nghĩa vụ của đơn.

## Tài liệu tham khảo

1. [Shopify Help Center — How order statuses work](https://help.shopify.com/en/manual/fulfillment/managing-orders/order-status): Tra cứu sự tách biệt giữa trạng thái đơn, thanh toán, thực hiện và trả hàng; đối chiếu cách một đơn hủy vẫn có thể còn việc tiền chưa xử lý.
2. [Shopify Admin GraphQL — Order](https://shopify.dev/docs/api/admin-graphql/latest/objects/Order): Tra cứu quan hệ giữa đơn, dòng, thực hiện, giao dịch, trả và hoàn để thiết kế dữ liệu đầu vào cho bản tổng hợp; không coi tên trạng thái của nhà cung cấp là chính sách bắt buộc của ca.
3. [Stripe — Refund and cancel payments](https://docs.stripe.com/refunds): Tra cứu hoàn một phần, khoản hoàn đang chờ hoặc thất bại và giới hạn trên khoản thu gốc; dùng để phân biệt nghĩa vụ phải hoàn với kết quả tiền thực tế.
