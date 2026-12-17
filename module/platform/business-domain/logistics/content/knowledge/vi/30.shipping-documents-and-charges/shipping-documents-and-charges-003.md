# Xác định khối lượng tính cước từ số đo và quy tắc dịch vụ

> **Trọng tâm bài học:** Chuyển số cân, kích thước ngoài và chính sách dịch vụ thành khối lượng tính cước có thể giải thích đến từng kiện. **Nguyên tắc cốt lõi:** Chỉ tính từ bộ số đo có hiệu lực, đúng đơn vị và đúng cấp làm tròn; sự kiện đến muộn, giao một phần hoặc lệch COD không tự cho phép sửa kết quả đã chốt.

## Mục tiêu học tập

- Phân biệt khối lượng thực tế, quy đổi và tính cước, đồng thời xác định đúng quan hệ đơn hàng, kiện, vận đơn và lần giao.
- Chuẩn hóa số đo gốc về kg, cm và tính khối lượng theo hệ số có đơn vị rõ ràng.
- Áp dụng mức tối thiểu, phép chọn lớn hơn và bước làm tròn đúng cấp theo phiên bản dịch vụ.
- Thiết kế dấu vết từ bản đo được duyệt đến kết quả từng kiện và tổng vận đơn.
- Xử lý quét trùng, bản tin sai thứ tự, mất kết nối và cân đo lại sau chốt mà không ghi đè lịch sử.
- Viết tiêu chí nghiệm thu phân biệt điều chỉnh khối lượng với kết quả giao một phần và đối soát COD.

Một kiện nhẹ nhưng chiếm nhiều chỗ trên xe có thể có khối lượng tính cước cao hơn khối lượng cân thực tế. Vì vậy, trường “khối lượng” trên phiếu gửi chưa đủ để xác định lượng vận chuyển dùng tra bảng cước. Cần biết đang đo vật gì, dùng đơn vị nào, áp dụng quy tắc dịch vụ nào, làm tròn ở đâu và chốt số liệu tại mốc bàn giao nào.

Bài học tập trung vào phân tích nghiệp vụ logistics đối với hàng hóa thông thường: từ số đo tại kho đến kết quả tính cước có thể giải thích và đối soát. Các hệ số, ngưỡng và mã dịch vụ dưới đây đều là **dữ liệu giả định phục vụ học tập**, không phải biểu cước của một hãng vận chuyển. Khi áp dụng thực tế phải dùng chính sách dịch vụ và thỏa thuận đã được phê duyệt.

## 1. Xác định đúng đối tượng được đo và được tính cước

### 1.1. Đơn hàng, kiện hàng, vận đơn và lần giao không đồng nhất

| Đối tượng | Ý nghĩa trong bài toán | Liên quan đến khối lượng tính cước |
|---|---|---|
| Đơn hàng | Nhu cầu mua bán hoặc yêu cầu thực hiện của khách hàng | Có thể gồm nhiều kiện, nhiều vận đơn; không mặc định là đơn vị làm tròn |
| Kiện hàng | Đơn vị đóng gói vật lý có mã nhận diện, được cân đo và bàn giao | Là nơi gắn bộ số đo, tình trạng bao gói và các lần cân đo |
| Vận đơn | Hồ sơ vận chuyển gắn với dịch vụ, chặng và tập kiện xác định | Có thể là phạm vi tra cước hoặc cộng kết quả của từng kiện, tùy chính sách |
| Lần giao | Một lần nhân viên thực hiện giao nhận tại điểm đến | Ghi nhận kết quả giao, bằng chứng giao hàng và tiền thu; không tự tạo ra một kiện mới |

Một đơn hàng gồm ba kiện không có nghĩa có ba đơn hàng. Một vận đơn giao hai lần cũng không có nghĩa khối lượng vật lý tự tăng gấp đôi. Ngược lại, nếu kho chia một kiện thành hai kiện mới trước khi xuất đi, số đo cũ không còn đại diện cho hai đơn vị vận chuyển mới.

BA cần làm rõ hai phạm vi độc lập:

- **Phạm vi xác định khối lượng:** tính riêng từng kiện hay tổng hợp trên tập kiện của vận đơn?
- **Phạm vi áp dụng cước:** dùng khối lượng đã xác định để tra bảng theo kiện, theo vận đơn hay theo một chặng vận chuyển?

Không suy ra phạm vi thứ hai chỉ từ cách in nhãn vận đơn.

### 1.2. Bốn loại khối lượng cần gọi đúng tên

| Thuật ngữ | Nội dung | Lỗi thường gặp |
|---|---|---|
| Khối lượng tịnh | Chỉ hàng hóa, không gồm bao bì | Dùng thay cho số cân của kiện đã đóng gói |
| Khối lượng thực tế cả bì | Khối lượng kiện trong trạng thái đóng gói được chấp nhận vận chuyển | Dùng số khai báo trước đóng gói làm số chính thức |
| Khối lượng quy đổi theo thể tích | Đại lượng quy đổi từ kích thước ngoài theo quy tắc dịch vụ | Cho rằng hệ số quy đổi luôn giống nhau ở mọi dịch vụ |
| Khối lượng tính cước | Kết quả sau khi chọn cơ sở tính, áp dụng mức tối thiểu, làm tròn và tổng hợp đúng quy tắc | Ghi đè lên khối lượng thực tế và làm mất dữ liệu gốc |

Khối lượng tính cước là dữ liệu dẫn xuất. Phải giữ được số cân và kích thước đầu vào để có thể tính lại hoặc giải thích chênh lệch.

## 2. Chuyển biểu quy tắc dịch vụ thành các quyết định rõ ràng

Trước khi viết công thức, cần chốt “hợp đồng tính toán” với bộ phận vận hành và phụ trách cước. Một nhãn như “hàng tiêu chuẩn” chưa đủ nếu cùng tên đó có nhiều phiên bản chính sách.

| Nhóm quy tắc | Câu hỏi phải có câu trả lời |
|---|---|
| Đối tượng áp dụng | Dịch vụ, tuyến, chiều vận chuyển, nhóm khách hàng nào? Có điều khoản hợp đồng riêng không? |
| Phiên bản | Phiên bản nào có hiệu lực? Dựa vào thời điểm nhận hàng, xuất kho hay mốc khác? Dùng múi giờ nào? |
| Đầu vào được chấp nhận | Số khách khai báo, cân tại điểm nhận, hay cân kiểm tra tại kho nào là căn cứ? Ai được duyệt thay đổi? |
| Chuẩn đo | Cân cả bì hay tịnh; kích thước ngoài sau đóng gói; đơn vị và độ chính xác bao nhiêu? |
| Quy đổi | Dùng công thức nào, hệ số bao nhiêu và có đơn vị gì? Có áp dụng cho mọi kiện của dịch vụ không? |
| Cách chọn | Lấy lớn hơn giữa khối lượng thực tế và quy đổi, hay dùng cơ sở khác đã thỏa thuận? |
| Mức tối thiểu | Áp dụng cho từng kiện hay cả vận đơn? |
| Làm tròn | Bước bao nhiêu; lên, xuống hay gần nhất; trước hay sau khi cộng; có làm tròn kích thước trước không? |
| Giới hạn nhận | Giới hạn từng chiều, chu vi, khối lượng và loại bao gói nào khiến kiện không đủ điều kiện? |
| Chốt và điều chỉnh | Mốc khóa kết quả; có cho cân lại, khiếu nại hoặc điều chỉnh cước sau khóa không? |

Không biến khoảng chưa rõ thành mặc định kỹ thuật. Nếu chưa biết làm tròn theo kiện hay vận đơn, kết quả chưa đủ căn cứ để ghi cước chính thức.

### Quy tắc minh họa R1

Để các ví dụ nhất quán, bài học sử dụng bộ quy tắc giả định sau:

- Dịch vụ `TC-A`, phiên bản `R1`, chiều đi; chỉ áp dụng cho kiện dạng hộp nằm trong giới hạn tiếp nhận của dịch vụ.
- Phiên bản được xác định theo thời điểm kho chấp nhận hàng. Ví dụ giả định tất cả kiện được nhận trong thời gian R1 có hiệu lực và không có điều khoản riêng.
- Dùng số cân cả bì và kích thước ngoài sau đóng gói đã được kho xác nhận. Dữ liệu hợp lệ có độ chính xác cân 0,01 kg, kích thước 0,1 cm; không làm tròn kích thước hoặc khối lượng quy đổi thêm trước khi so sánh.
- Khối lượng quy đổi: thể tích tính bằng cm³ chia cho hệ số **5.000 cm³/kg**.
- Với **từng kiện**, chọn giá trị lớn nhất giữa khối lượng thực tế, khối lượng quy đổi và mức tối thiểu 0,5 kg; sau đó làm tròn **lên** bội số 0,5 kg.
- Khối lượng tính cước của vận đơn là tổng kết quả của các kiện đang có hiệu lực trong vận đơn đó. Không làm tròn lại tổng này.
- Không tự chọn số đo lớn nhất trong lịch sử. Chỉ dùng bộ số đo có hiệu lực đã được duyệt theo quy trình cân đo.

R1 là quy tắc hoàn chỉnh cho phần tính khối lượng trong các ví dụ. Nó không quy định giá tiền, phụ phí hay điều kiện tiếp nhận cụ thể ngoài phạm vi minh họa.

## 3. Chuẩn hóa số đo và thực hiện tính toán theo đúng thứ tự

### 3.1. Kiểm tra dữ liệu vật lý trước khi tính

Bộ số đo phải thuộc **cùng một kiện trong cùng trạng thái đóng gói**. Không ghép chiều dài từ lần đo thứ nhất, chiều rộng từ lần thứ hai và chiều cao từ lần thứ ba để tạo một bộ kích thước chưa từng tồn tại.

Đối với kiện hộp trong R1:

1. Xác nhận mã kiện, vận đơn và trạng thái bao gói.
2. Xác nhận số cân cả bì cùng ba kích thước ngoài, có đơn vị rõ ràng.
3. Kiểm tra mỗi giá trị đều dương, nằm trong khả năng đo của thiết bị và có độ chính xác phù hợp quy định.
4. Kiểm tra điều kiện tiếp nhận của dịch vụ; dữ liệu hợp lệ về định dạng chưa có nghĩa kiện đủ điều kiện vận chuyển.
5. Chọn đúng bản ghi cân đo được xác nhận. Nếu phải cân lại, giữ bản ghi cũ và lý do thay thế.

Giá trị thiếu không phải số 0. Nhận một kiện có khối lượng nhưng thiếu chiều cao thì chưa đủ dữ liệu tính theo R1. Không tự lấy kích thước trung bình từ loại sản phẩm để tạo cước chính thức. Nếu cần báo giá tạm thời theo thông tin khai báo, phải ghi rõ đó là ước tính và tách khỏi kết quả đã xác nhận tại kho.

Với bao mềm, kiện không vuông hoặc hàng nhô ra ngoài, cần có quy định đo riêng đã được duyệt. Không tự dùng thể tích hình học của hàng bên trong khi dịch vụ yêu cầu kích thước bao ngoài của kiện đã đóng gói.

### 3.2. Chuẩn hóa đơn vị

Các phép đổi thường gặp:

- 1 kg = 1.000 g.
- 1 cm = 10 mm.
- 1 m = 100 cm, nên 1 m³ = 1.000.000 cm³.

Ví dụ số đo `400 × 300 × 200 mm`, khối lượng `3.200 g` tương ứng `40 × 30 × 20 cm`, khối lượng `3,20 kg`. Số “3.200” ở đây là ba nghìn hai trăm gam theo cách ghi trong ví dụ, không phải 3,2 gam. Biểu mẫu nhập liệu và giao tiếp thiết bị phải thống nhất dấu thập phân, dấu phân nhóm và đơn vị để tránh cách hiểu này.

Phải đổi từng chiều về cm trước khi nhân khi sử dụng hệ số R1. Chia thể tích tính bằng mm³ trực tiếp cho 5.000 sẽ cho kết quả sai đơn vị.

### 3.3. Công thức R1 theo từng kiện

Gọi:

- `m`: khối lượng thực tế cả bì, đơn vị kg.
- `L, W, H`: chiều dài, rộng, cao ngoài, đơn vị cm.
- `D`: hệ số quy đổi, đơn vị cm³/kg; trong R1 là 5.000.
- `m_min`: mức tối thiểu 0,5 kg.
- `s`: bước làm tròn 0,5 kg.

Công thức:

```text
V_cm3       = L × W × H
m_quy_doi   = V_cm3 / D
m_co_so     = max(m, m_quy_doi, m_min)
m_tinh_cuoc = ceil(m_co_so / s) × s
```

`ceil(x)` là số nguyên nhỏ nhất không nhỏ hơn `x`. Vì vậy giá trị đã đúng bội số không bị tăng thêm một bước.

| Khối lượng cơ sở | Kết quả làm tròn lên bước 0,5 kg |
|---:|---:|
| 0,50 kg | 0,50 kg |
| 0,51 kg | 1,00 kg |
| 4,80 kg | 5,00 kg |
| 5,00 kg | 5,00 kg |
| 5,01 kg | 5,50 kg |

Các giá trị ở bảng là khối lượng cơ sở sau khi chọn theo công thức, không phải luôn là số cân. Khi triển khai, số thập phân cần được xử lý chính xác để 5,00 không bị hiểu thành 5,000000…1 rồi nhảy lên 5,50. Việc hiển thị ít chữ số hơn không được làm thay đổi giá trị dùng tính toán.

### 3.4. Tổng hợp sau khi tính đúng cấp

Với tập kiện có hiệu lực `P` của vận đơn trong R1:

```text
m_van_don = tổng m_tinh_cuoc[p], với p thuộc P
```

Không thay thế bằng `max(tổng khối lượng thực tế, tổng khối lượng quy đổi)` nếu chính sách yêu cầu chọn và làm tròn từng kiện. Hai công thức có thể cùng đúng ở một số dữ liệu đơn giản, nhưng không tương đương về nghiệp vụ.

## 4. Sản phẩm mẫu: từ tiếp nhận đến kết quả trên vận đơn

### 4.1. Bối cảnh và đầu vào

Đơn hàng `DH-101` có ba kiện đã đóng gói, không có kiện nào bị loại vì giới hạn nhận hàng. Kho xác nhận số đo theo R1. Phân bổ vận chuyển:

- `VD-101A`: kiện `K-A` và `K-B`.
- `VD-101B`: kiện `K-C`.

| Kiện | Kích thước ngoài, cm | Thể tích, cm³ | Cân cả bì, kg |
|---|---:|---:|---:|
| K-A | 40 × 30 × 20 | 24.000 | 3,20 |
| K-B | 30 × 20 × 15 | 9.000 | 2,10 |
| K-C | 20 × 20 × 10 | 4.000 | 0,70 |

### 4.2. Tính và giải thích từng bước

| Kiện | Quy đổi, kg | Giá trị chi phối trước làm tròn | Cơ sở, kg | Tính cước, kg |
|---|---:|---|---:|---:|
| K-A | 24.000 / 5.000 = 4,80 | Quy đổi lớn hơn cân thực tế | 4,80 | 5,00 |
| K-B | 9.000 / 5.000 = 1,80 | Cân thực tế lớn hơn quy đổi | 2,10 | 2,50 |
| K-C | 4.000 / 5.000 = 0,80 | Quy đổi lớn hơn cân thực tế | 0,80 | 1,00 |

Kết quả:

- `VD-101A`: 5,00 + 2,50 = **7,50 kg**.
- `VD-101B`: **1,00 kg**.
- Tổng khối lượng tính cước các vận đơn của đơn hàng: **8,50 kg**, chỉ phục vụ tổng hợp. Không dùng tổng cấp đơn hàng này để tra một bảng cước theo vận đơn.

Một báo cáo muốn giải thích cho khách hàng cần thể hiện cả khối lượng thực tế, quy đổi, bước làm tròn và phiên bản R1. Chỉ hiển thị “khối lượng: 7,50 kg” sẽ khiến người nhận hiểu nhầm đó là số cân thực tế của VD-101A.

### 4.3. Vì sao thứ tự tính tạo ra chênh lệch?

Xét riêng `VD-101A`, vẫn giữ nguyên hai kiện:

- Cách đúng theo R1: làm tròn 4,80 thành 5,00; làm tròn 2,10 thành 2,50; tổng **7,50 kg**.
- Nếu chọn lớn hơn cho từng kiện rồi cộng trước khi làm tròn: 4,80 + 2,10 = 6,90; làm tròn thành **7,00 kg**.
- Nếu cộng số cân và số quy đổi trước rồi chọn: tổng cân 5,30; tổng quy đổi 6,60; chọn 6,60 và làm tròn thành **7,00 kg**.

Hai cách sau không thực hiện R1. Không gọi chúng sai trong mọi dịch vụ; chúng chỉ hợp lệ nếu dịch vụ có quy tắc tương ứng đã được chấp thuận. BA phải ghi rõ cấp chọn lớn hơn và cấp làm tròn, không chỉ viết “lấy giá trị lớn hơn và làm tròn”.

### 4.4. Cùng số đo nhưng khác dịch vụ

Giả sử một dịch vụ khác có hệ số giả định 6.000 cm³/kg, còn mọi quy tắc của ví dụ giữ nguyên. Với K-A:

```text
Quy đổi = 24.000 / 6.000 = 4,00 kg
Cơ sở = max(3,20; 4,00; 0,50) = 4,00 kg
Tính cước = 4,00 kg
```

K-A có 5,00 kg theo R1 nhưng 4,00 kg theo bộ quy tắc khác. Không được lấy kết quả theo dịch vụ cũ sau khi đã đổi dịch vụ; cần tính lại và ghi nhận thay đổi. Cũng không thể kết luận dịch vụ thứ hai rẻ hơn chỉ từ khối lượng, vì giá theo bậc và phụ phí có thể khác.

### 4.5. Phiếu kết quả hoàn chỉnh và quyết định thiết kế

Phiếu giả định `KQ-101/R1-01` dưới đây là sản phẩm bàn giao giữa kho và bộ phận cước sau khi xác nhận ba bộ số đo tại mục 4.1. Mỗi tham chiếu số đo đại diện cho một bản ghi kho đã duyệt, chứa số đo và đơn vị gốc; người có quyền đối soát mới được mở hồ sơ bằng chứng đi kèm.

| Trường của phiếu | Giá trị đã chốt |
|---|---|
| Đơn hàng và phạm vi | DH-101; VD-101A gồm K-A, K-B; VD-101B gồm K-C |
| Dịch vụ, chính sách | TC-A/R1, chiều đi, phiên bản được chọn theo thời điểm kho chấp nhận hàng |
| Nguồn có hiệu lực | K-A: bản đo kho E02; K-B: bản đo kho EB01; K-C: bản đo kho EC01 |
| Bộ số đo được chọn | K-A: 3,20 kg, 40 × 30 × 20 cm; K-B: 2,10 kg, 30 × 20 × 15 cm; K-C: 0,70 kg, 20 × 20 × 10 cm |
| Thông số tính | D = 5.000 cm³/kg; tối thiểu 0,50 kg/kiện; làm tròn lên bước 0,50 kg/kiện; không làm tròn lại tổng |
| Kết quả từng kiện | K-A: quy đổi 4,80 → cơ sở 4,80 → tính cước 5,00 kg; K-B: 1,80 → 2,10 → 2,50 kg; K-C: 0,80 → 0,80 → 1,00 kg |
| Kết quả theo vận đơn | VD-101A: 7,50 kg; VD-101B: 1,00 kg |
| Trạng thái và bàn giao | Đã chốt đầu vào khối lượng; gửi mã phiếu và kết quả theo từng vận đơn cho bộ phận cước, chưa xác định giá tiền hoặc COD |

Ba quyết định thiết kế cần giữ khi triển khai phiếu:

1. **Tham chiếu bản đo thay vì chỉ giữ số kg cuối:** Kho phải giải thích được bao gói và nguồn cân đo nào tạo ra kết quả. E02 không thể bị thay bằng bản khai báo đến muộn chỉ vì thời điểm nhận bản tin mới hơn.
2. **Chốt tập kiện theo từng vận đơn:** K-A và K-B cộng thành 7,50 kg nhưng K-C thuộc VD-101B. Tổng 8,50 kg cấp đơn hàng là chỉ số tổng hợp, không trở thành một vận đơn tính cước mới.
3. **Giữ thông số và các bước trung gian:** Các giá trị quy đổi, cơ sở và sau làm tròn giúp đối soát phát hiện được lỗi cộng trước làm tròn; chỉ lưu tên R1 hoặc tổng cuối không đủ để kiểm chứng.

**Nhánh ngoại lệ của cùng hồ sơ:** Nếu E02 được phát lại nguyên nội dung, phiếu vẫn giữ một tác động của K-A, VD-101A vẫn 7,50 kg. Nếu sau chốt xuất hiện bộ số đo mới của K-A như mục 5.4, phiếu gốc không bị sửa ngầm: trước phê duyệt vẫn dùng 7,50 kg; khi được duyệt điều chỉnh theo R1, lập phiếu kế tiếp tham chiếu `KQ-101/R1-01`, ghi K-A thành 6,00 kg và VD-101A thành 8,50 kg. Đây là tăng 1,00 kg đầu vào tính cước, chưa phải một khoản tiền thu thêm đã được xác định.

## 5. Số đo có hiệu lực, bàn giao và các ngoại lệ vận hành

### 5.1. Chọn số đo theo bằng chứng, không theo thứ tự bản tin đến

Một luồng hợp lý có thể là:

```mermaid
flowchart TD
    A["Khách khai báo số đo tạm"] --> B["Nhận kiện tại điểm gửi"]
    B --> C["Kho cân đo và xác nhận bộ số đo"]
    C --> D{"Đủ số đo, đúng đơn vị và đủ điều kiện dịch vụ?"}
    D -->|Không| E["Giữ chờ bổ sung hoặc xử lý ngoại lệ"]
    E --> C
    D -->|Có| F["Chọn phiên bản và tính theo từng kiện"]
    F --> G["Chốt tập kiện và kết quả vận đơn"]
    G --> H["Bàn giao vận chuyển"]
    H --> I["Giao hoặc hoàn và đối soát"]
    G --> J["Số đo mới sau chốt: đề nghị điều chỉnh"]
    J --> K{"Có phê duyệt hợp lệ?"}
    K -->|Có| L["Lập kết quả điều chỉnh, giữ bản gốc"]
    K -->|Không| M["Giữ kết quả chốt, lưu hồ sơ ngoại lệ"]
```

Đây là luồng minh họa; mốc chốt phải theo dịch vụ. Bản ghi đến sau không nhất thiết được đo sau, và bản ghi được đo sau chưa chắc có thẩm quyền thay số đo đã chốt.

Ví dụ K-A có các sự kiện:

| Sự kiện | Thời điểm quan sát | Thời điểm hệ thống nhận | Nội dung và cách xử lý |
|---|---|---|---|
| E01 | 08:10 | 08:11 | Điểm gửi ghi nhận số khai báo; chỉ là ước tính |
| E02 | 09:00 | 09:01 | Kho cân đo, xác nhận bộ số đo 40 × 30 × 20 cm; được chọn làm đầu vào |
| E03 | 08:30 | 09:05 | Thiết bị điểm gửi mất mạng rồi gửi bù số đo cũ; không ghi đè E02 chỉ vì đến muộn |
| E04 | 09:00 | 09:06 | Gửi lại đúng sự kiện E02 do thử lại; không tạo lần tính cước hay khoản thu thứ hai |

Ở dòng E04, E04 chỉ là nhãn dòng nhật ký nhận bản tin; khóa sự kiện nghiệp vụ trong bản tin phát lại vẫn là E02, cùng nguồn phát và nguyên nội dung. Không được coi hai sự kiện nghiệp vụ khác mã là trùng chỉ vì số đo giống nhau.

Một lần cân lại thật sự cần mã sự kiện mới, lý do và mối liên hệ với bản đo bị thay thế. Không gộp mọi lần quét cùng mã kiện thành sự kiện trùng: quét nhận, quét cân và quét bàn giao là các sự kiện nghiệp vụ khác nhau.

### 5.2. Bảng xử lý các tình huống thường gặp

| Tình huống | Quyết định cần thiết | Kết quả mong đợi |
|---|---|---|
| Thiếu một chiều hoặc không có đơn vị | Chặn xác nhận, yêu cầu bổ sung hoặc xử lý ngoại lệ được duyệt | Không có khối lượng chính thức từ dữ liệu không đủ |
| Cân đo vượt ngưỡng thiết bị hoặc bất thường lớn | Cân đo lại, kiểm tra đơn vị và bao gói | Không tự cắt giá trị về ngưỡng cho qua |
| Kiện quá giới hạn tiếp nhận dịch vụ | Chuyển xử lý ngoại lệ hoặc chọn dịch vụ phù hợp theo thẩm quyền | Không coi việc tính ra một số kg là đã đủ điều kiện nhận |
| Cùng sự kiện được gửi lại | Nhận diện bằng mã sự kiện và nguồn phát; kiểm tra nội dung nhất quán | Kết quả và khoản ghi nhận không bị nhân đôi |
| Cùng mã sự kiện nhưng dữ liệu khác | Đánh dấu xung đột, không tùy tiện lấy bản đến sau | Có dấu vết điều tra nguồn dữ liệu |
| Cân lại sau khi đóng thêm bao bì | Tạo bộ số đo mới cho trạng thái bao gói mới, xét quyền thay thế | Không ghép số cân mới với kích thước cũ mà chưa xác nhận |
| Đóng lại một kiện thành hai kiện | Kết thúc hiệu lực kiện cũ, tạo quan hệ tách và đo hai kiện mới | Không cộng cả kiện cũ lẫn hai kiện mới |
| Gộp hai kiện thành một | Xác nhận bao gói mới và quan hệ thay thế | Không lấy tổng khối lượng tính cước cũ làm số đo của kiện mới |
| Cập nhật đến sau lúc chốt | Áp dụng quy trình điều chỉnh, không sửa ngầm lịch sử | Phân biệt kết quả đã chốt và kết quả điều chỉnh |
| Mất kết nối tại kho | Lưu sự kiện chờ đồng bộ với thời điểm đo, thiết bị, người thực hiện | Trạng thái chưa đồng bộ không bị hiển thị là đã chốt thành công |

Nếu hệ thống hiển thị tính tạm khi mất kết nối, cần đánh dấu rõ và kiểm tra phiên bản chính sách khi đồng bộ. Không để màn hình ngoại tuyến cam kết kết quả cuối cùng khi chưa đủ bằng chứng hoặc thẩm quyền xác nhận.

### 5.3. Giao một phần, giao lại và hoàn hàng

Giả sử VD-101A đã được nhận vận chuyển đủ K-A và K-B với 7,50 kg theo R1. Đến điểm nhận chỉ giao thành công K-A, K-B hẹn giao lại:

- Kết quả lần giao phải gắn với từng kiện và bằng chứng giao hàng tương ứng.
- Khối lượng được giao thành công của lần đó có thể báo cáo riêng, nhưng không ghi đè 7,50 kg của phạm vi vận chuyển đã chốt.
- Không tự giảm cước xuống còn 5,00 kg chỉ vì một kiện chưa giao; chính sách giao lại, hoàn và điều chỉnh quyết định các khoản liên quan.
- Lần giao tiếp theo của K-B không tự cộng thêm 2,50 kg vào khối lượng ban đầu. Nếu có phí phát sinh, ghi thành khoản theo quy tắc riêng.

Nếu một kiện bị hủy **trước khi được tiếp nhận vận chuyển**, cần xác định nó có nằm trong tập kiện được chốt hay không. Trường hợp này khác với kiện đã nhận vận chuyển nhưng giao không thành công. Khi có chặng hoàn, phải xác định dịch vụ và quy tắc của chặng hoàn thay vì mặc định tái sử dụng cước chiều đi.

### 5.4. Điều chỉnh sau chốt

Ví dụ sau khi chốt K-A ở 5,00 kg, kho xác minh việc đóng gói lại làm kích thước thành `42 × 30 × 22 cm`, số cân `3,40 kg`:

```text
Thể tích mới = 42 × 30 × 22 = 27.720 cm³
Quy đổi mới = 27.720 / 5.000 = 5,544 kg
Khối lượng tính cước mới theo R1 = 6,00 kg
Chênh lệch khối lượng tính cước = +1,00 kg
```

Điều này mới xác định chênh lệch kg theo cùng R1, chưa xác định số tiền phải thu thêm. Giá có thể theo bậc, mức tối thiểu hoặc điều khoản khác. Hồ sơ điều chỉnh cần có số đo cũ/mới, bằng chứng, lý do, người duyệt và tham chiếu kết quả gốc. Nếu chính sách không cho thay thế tại mốc đó, chuyển ngoại lệ thay vì tự ghi đè.

## 6. Dữ liệu đủ để truy vết và giải thích kết quả

Không cần biến bài toán thành một thiết kế công nghệ phức tạp. Tuy nhiên, thiếu một số dấu vết cơ bản sẽ làm vận hành không giải thích được vì sao cước thay đổi sau bàn giao.

| Nhóm thông tin | Nội dung cần lưu |
|---|---|
| Nhận diện và phạm vi | Mã đơn, mã kiện, vận đơn/chặng; tập kiện và phiên bản phân bổ có hiệu lực |
| Số đo gốc | Số cân, ba chiều, đơn vị gốc; nguồn đo, mã thiết bị hoặc trạm nếu có |
| Chuẩn hóa | Khối lượng kg, kích thước cm, quy tắc chuyển đơn vị, độ chính xác áp dụng |
| Bằng chứng nghiệp vụ | Người xác nhận, địa điểm đo, ảnh/phiếu cân nếu quy trình yêu cầu; quyền truy cập phù hợp |
| Thời gian | Thời điểm đo, thời điểm nhận dữ liệu, thời điểm duyệt/chốt; múi giờ rõ ràng |
| Quan hệ sự kiện | Mã sự kiện, nguồn phát, bản bị thay thế, lý do cân lại hoặc đóng gói lại |
| Quy tắc | Mã dịch vụ, phiên bản chính sách, hệ số, mức tối thiểu, cách chọn và cách làm tròn |
| Kết quả | Quy đổi, giá trị cơ sở, yếu tố chi phối, khối lượng tính cước từng kiện và tổng đúng phạm vi |
| Lịch sử điều chỉnh | Kết quả gốc, kết quả mới, người duyệt, lý do và tham chiếu hồ sơ tính/điều chỉnh cước |

Chỉ mã phiên bản là chưa đủ nếu cấu hình của phiên bản đó vẫn có thể bị sửa ngầm. Quy trình phải bảo đảm truy xuất lại được nội dung quy tắc đã dùng, bằng phiên bản bất biến hoặc bản lưu thông số tại thời điểm tính.

Một màn hình đối soát hữu ích có thể giải thích ngắn gọn:

> K-A: cân 3,20 kg; quy đổi 4,80 kg từ 40 × 30 × 20 cm, hệ số 5.000; chọn 4,80 kg, làm tròn lên bước 0,50 kg thành 5,00 kg. Nguồn: lần đo kho E02 đã xác nhận. Chính sách: TC-A/R1.

Không đưa toàn bộ ảnh, thông tin người nhận hoặc chi tiết không cần thiết vào mọi báo cáo. Mục tiêu là dữ liệu đủ kiểm tra bởi người có thẩm quyền, không phải phát tán hồ sơ vận chuyển.

## 7. Tiêu chí nghiệm thu cho chức năng xác định khối lượng tính cước

Các tiêu chí phải kiểm tra được cả kết quả số học và ảnh hưởng đến vận hành. Không chỉ thử một kiện có cân thực tế lớn hơn quy đổi.

| Mã | Dữ kiện theo R1 | Kết quả mong đợi |
|---|---|---|
| AC01 | K-A: 3,20 kg; 40 × 30 × 20 cm | Quy đổi 4,80 kg; tính cước 5,00 kg; hiển thị yếu tố chi phối là quy đổi |
| AC02 | K-B: 2,10 kg; 30 × 20 × 15 cm | Quy đổi 1,80 kg; tính cước 2,50 kg; yếu tố chi phối là cân thực tế |
| AC03 | 0,10 kg; 10 × 10 × 10 cm | Quy đổi 0,20 kg; áp mức tối thiểu; tính cước 0,50 kg |
| AC04 | 5,00 kg; 10 × 10 × 10 cm | Cơ sở 5,00 kg; không tăng thành 5,50 kg |
| AC05 | 5,01 kg; 10 × 10 × 10 cm | Cơ sở 5,01 kg; tính cước 5,50 kg |
| AC06 | K-A được gửi bằng 3.200 g và 400 × 300 × 200 mm | Kết quả bằng AC01 sau chuẩn hóa; không thay dữ liệu gốc |
| AC07 | VD-101A gồm K-A, K-B, đều có hiệu lực | Tổng 7,50 kg; không thành 7,00 kg do cộng trước làm tròn |
| AC08 | Thiếu chiều cao, không có đơn vị hoặc giá trị không dương | Không chốt kết quả; nêu rõ trường lỗi, không dùng 0 để tiếp tục |
| AC09 | Phát lại đúng sự kiện xác nhận đo của K-A | Chỉ một tác động nghiệp vụ; không thêm kg hoặc khoản cước thứ hai |
| AC10 | Sự kiện đo cũ đến sau E02 do mất mạng | E02 vẫn có hiệu lực nếu không có quyết định thay thế; giữ được cả thời điểm đo và nhận |
| AC11 | K-A giao thành công, K-B hẹn lại | Cập nhật kết quả từng kiện và bằng chứng; giữ khối lượng vận đơn đã chốt 7,50 kg |
| AC12 | Cân đo lại K-A với 42 × 30 × 22 cm, 3,40 kg sau chốt | Chuyển đúng quy trình duyệt điều chỉnh; nếu được duyệt theo R1, bản mới 6,00 kg, không xóa bản gốc |
| AC13 | Một kiện bị tách làm hai trước chốt | Tập kiện chỉ gồm hai kiện thay thế có số đo hợp lệ; không cộng kiện cũ |
| AC14 | Đổi hệ số sang dịch vụ giả định 6.000 cho K-A | Tính lại thành 4,00 kg theo bộ quy tắc mới; lưu liên hệ thay đổi dịch vụ |

Đối với giới hạn tiếp nhận, cần bổ sung ca đúng biên và vượt biên từ chính cấu hình dịch vụ được phê duyệt; bài học không tự đặt giới hạn kích thước hay cân nặng thực tế.

### Kiểm tra mối liên hệ với chứng từ và COD

Khối lượng tính cước giải thích một đầu vào cước vận chuyển. Nó không tự xác định toàn bộ nghĩa vụ tiền:

- Phiếu cân và nhật ký đo chứng minh đầu vào vật lý.
- Vận đơn xác định tập kiện, dịch vụ và trách nhiệm vận chuyển.
- Bằng chứng giao hàng xác nhận kết quả bàn giao, đặc biệt khi giao một phần.
- Bảng kê COD dùng đối soát tiền thu hộ; khoản tiền hàng không phải khối lượng và cũng không phải mặc nhiên là cước vận chuyển.

Nếu bảng kê COD lệch tiền trong lúc số đo không thay đổi, mở đối soát tiền theo bằng chứng giao và thu. Không sửa khối lượng để ép số tiền khớp. Nếu một bên cho rằng lệch do cước, cần truy ngược đúng dòng cước, quy tắc giá, khối lượng đã chốt và thỏa thuận bên chịu phí. Giao một phần cũng không cho phép tự chia COD theo tỷ lệ kg nếu không có quy tắc đã được chấp thuận.

## Lỗi thường gặp và cách sửa

| Biểu hiện hoặc cách làm sai | Nguyên nhân và hệ quả vận hành | Cách sửa cụ thể |
|---|---|---|
| Ghi 400 × 300 × 200 mm rồi chia trực tiếp cho hệ số 5.000 cm³/kg | Không chuẩn hóa từng chiều; thể tích và khối lượng quy đổi sai theo lũy thừa của đơn vị | Giữ số đo gốc, đổi thành 40 × 30 × 20 cm rồi tính 24.000 / 5.000 = 4,80 kg |
| Lấy tổng cơ sở của K-A và K-B rồi mới làm tròn thành 7,00 kg | Nhầm cấp làm tròn của R1; thiếu 0,50 kg so với khối lượng phải dùng tra cước | Tính K-A 5,00 kg, K-B 2,50 kg trước, tổng VD-101A 7,50 kg; dùng cặp này làm ca phát hiện lỗi |
| Tự dùng hệ số 5.000 cho mọi dịch vụ hoặc lấy chính sách hiện tại tính lại lịch sử | Coi hệ số là hằng số chung; kết quả sau đổi dịch vụ hoặc sau đối soát không khớp hồ sơ đã chốt | Chọn chính sách theo dịch vụ, hợp đồng và mốc hiệu lực; lưu đủ thông số bất biến, tính lại có tham chiếu nếu đổi dịch vụ |
| Điền chiều cao thiếu bằng 0 hoặc ghép số cân mới với kích thước cũ | Dữ liệu trông có vẻ đầy đủ nhưng không đại diện cho một trạng thái đóng gói; có thể bỏ qua phần thể tích chi phối | Chặn chốt, yêu cầu bộ đo đầy đủ của cùng kiện và bao gói; chỉ cho ước tính tách biệt khi quy trình cho phép |
| Bản khai báo cũ đến muộn hoặc E02 phát lại làm thay kết quả đã xác nhận | Dùng thứ tự bản tin nhận thay cho thẩm quyền và định danh sự kiện; có thể ghi đè sai hoặc tạo tác động kép | Kiểm tra mã sự kiện và nguồn; phát lại cùng nội dung không thêm tác động, trùng mã khác nội dung chuyển xung đột; bản thay thế phải được duyệt |
| K-B giao lại nên cộng thêm 2,50 kg, hoặc lệch COD nên sửa kg cho khớp tiền | Trộn lần giao, tiền thu hộ và phạm vi vận chuyển; làm hỏng cả cước lẫn đối soát | Giữ khối lượng gốc của vận đơn, ghi kết quả từng lần giao; đối soát lệch COD bằng bảng kê và bằng chứng thu, điều chỉnh cước bằng hồ sơ riêng |
| Kiện cũ bị tách nhưng vẫn cộng cùng hai kiện mới | Không kết thúc hiệu lực mã kiện cũ; khối lượng bị tính hai lần dù phép tính mỗi kiện đúng | Lưu quan hệ thay thế, chốt lại tập kiện có hiệu lực và kiểm tra không còn mã kiện cũ trong tổng |

## Bài thực hành

Các bài sau là tình huống độc lập. Tất cả số đo, mã hồ sơ và số tiền là giả định; các kiện hộp đều nằm trong giới hạn tiếp nhận, trừ khi đề yêu cầu chặn do thiếu dữ liệu. Dùng R1 ở mục 2, không tự cộng các vận đơn giữa các bài.

### Bài 1. Chuẩn hóa số đo và giải thích kết quả

Vận đơn `VD-BT1` có một kiện `BT1-A`, cân cả bì `2750 g`, kích thước `500 × 250 × 200 mm`. Kho đã xác nhận bộ số đo, chưa chốt kết quả.

Yêu cầu: đổi về kg và cm; tính thể tích, khối lượng quy đổi, cơ sở và tính cước; viết một dòng giải thích để bàn giao bộ phận cước. Nêu ít nhất ba thông tin truy vết phải giữ bên cạnh kết quả cuối.

### Bài 2. Phát hiện lỗi làm tròn sai cấp và kiểm tra biên

Vận đơn `VD-BT2` có hai kiện `BT2-A`, `BT2-B`, mỗi kiện cân 1,01 kg và có kích thước 10 × 10 × 10 cm. Kho đã xác nhận cả hai bộ đo.

Yêu cầu:

1. Tính đúng khối lượng mỗi kiện và tổng vận đơn theo R1.
2. Tính kết quả của cách sai: cộng các khối lượng cơ sở rồi mới làm tròn tổng. Chỉ ra chênh lệch và vì sao bộ dữ liệu này phát hiện được lỗi.
3. Thiết kế bảng kết quả mong đợi cho hai ca kiểm thử **độc lập**, không cộng vào VD-BT2: kiện X cân 1,00 kg và kiện Y cân 1,01 kg, cùng kích thước 10 × 10 × 10 cm. Nêu lỗi bị phát hiện nếu X tăng thành 1,50 kg.

### Bài 3. Truy vết giao một phần, sự kiện trùng và lệch COD

Vận đơn `VD-LT1` gồm hai kiện hộp đã được tiếp nhận và xác nhận số đo. Cả hai trong giới hạn dịch vụ. Áp dụng đúng R1, không có phụ phí hay điều chỉnh:

| Kiện | Cân cả bì, kg | Kích thước ngoài, cm |
|---|---:|---:|
| LT-A | 1,26 | 25 × 20 × 15 |
| LT-B | 0,35 | 10 × 10 × 10 |

Sau đó xảy ra ba sự kiện vận hành độc lập với phép tính ban đầu:

1. Thiết bị gửi lại đúng sự kiện đo đã xác nhận của LT-A.
2. Lần giao đầu giao thành công LT-A; LT-B người nhận hẹn lại, có ghi nhận kết quả riêng.
3. Nhân viên đối soát báo bảng kê thu hộ lệch tiền, nhưng chưa có bằng chứng số đo sai hoặc chính sách cước thay đổi.

Yêu cầu:

- Tính khối lượng quy đổi và tính cước từng kiện, rồi tổng của VD-LT1.
- Chỉ ra các dữ liệu phải giữ để giải thích kết quả.
- Xác định ba sự kiện trên có tự làm thay đổi khối lượng đã chốt không; nêu xử lý phù hợp.
- Nếu bỏ quy tắc làm tròn theo kiện và cộng cơ sở trước rồi làm tròn, kết quả có khác không?

### Bài 4. Thiết kế luồng duyệt điều chỉnh với sự kiện sai thứ tự

Vận đơn `VD-BT4` áp dụng R1. Lúc 09:10 kho đã chốt đủ hai kiện từ các bản đo được duyệt:

| Kiện | Bản đo | Thời điểm đo | Cân cả bì, kg | Kích thước, cm |
|---|---|---|---:|---:|
| BT4-A | E10 | 09:00 | 1,20 | 30 × 20 × 10 |
| BT4-B | E11 | 09:05 | 0,40 | 10 × 10 × 10 |

Mọi mốc dưới đây thuộc cùng một ngày, cùng múi giờ vận hành. Tập kiện vận đơn không đổi; các sự kiện tiếp theo là:

| Mốc nhận hoặc xử lý | Dữ kiện |
|---|---|
| 09:20 | Nhận E09 do điểm gửi mất kết nối: số khách khai báo cho BT4-A từ 08:55 là 1,00 kg và 20 × 20 × 10 cm; không có quyền thay bản đo kho |
| 09:21 | Nhận lại E10 nguyên nội dung và cùng nguồn phát |
| 09:22 | Nhận E12: kho đo lại BT4-A lúc 09:15 sau đóng thêm bao bì, 1,30 kg và 40 × 20 × 10 cm; đề nghị thay E10 nhưng chưa được duyệt |
| 09:30 | Người có thẩm quyền phê duyệt E12 thay E10 theo cùng R1, cho phép lập kết quả điều chỉnh sau chốt |
| 10:00 | Bằng chứng giao xác nhận BT4-A giao thành công, BT4-B hẹn lại. Theo phân bổ thu hộ đã duyệt, riêng kiện BT4-A phải thu 300.000 đồng và thực thu 280.000 đồng; BT4-B không có khoản COD phải thu tại lần này |

Yêu cầu:

1. Lập bảng kết quả từng kiện và tổng trước 09:20, tại 09:22 và sau phê duyệt 09:30; phân biệt kết quả có hiệu lực với kết quả tính đề nghị.
2. Quyết định tác động của E09, E10 phát lại và E12; nêu hồ sơ tối thiểu cần giữ để truy vết lần điều chỉnh.
3. Viết bốn tiêu chí Given–When–Then riêng cho bản tin đến muộn, phát lại, duyệt điều chỉnh và giao một phần kèm lệch COD.
4. Tính chênh lệch COD phải đối soát và giải thích vì sao không dùng chênh lệch đó để sửa khối lượng.

<details>
<summary>Đáp án gợi ý cho 4 bài thực hành</summary>

### Đáp án Bài 1

`2750 g = 2,75 kg`; `500 × 250 × 200 mm = 50 × 25 × 20 cm`. Thể tích là 25.000 cm³, quy đổi 5,00 kg, cơ sở `max(2,75; 5,00; 0,50) = 5,00 kg`. Kết quả kiện và VD-BT1 đều **5,00 kg**; không tăng thêm bước vì cơ sở đã là bội số 0,50 kg.

Dòng bàn giao mẫu: “BT1-A, cân 2,75 kg, quy đổi 5,00 kg từ 50 × 25 × 20 cm, TC-A/R1; quy đổi chi phối, làm tròn lên bước 0,50 kg được 5,00 kg; VD-BT1 gồm duy nhất kiện này.” Giữ số đo và đơn vị gốc, mã bản đo kèm người xác nhận, thời điểm đo/nhận, tập kiện và thông số R1. Những dấu vết đó giúp tái hiện phép tính thay vì chỉ tin vào số cuối.

### Đáp án Bài 2

1. Mỗi kiện có thể tích 1.000 cm³, quy đổi 0,20 kg, cơ sở 1,01 kg và tính cước **1,50 kg**. Tổng đúng VD-BT2 là **3,00 kg** vì R1 làm tròn từng kiện.
2. Cách sai cho cơ sở cộng 2,02 kg rồi làm tròn thành **2,50 kg**, thấp hơn đúng 0,50 kg. Hai kết quả khác nhau nên đây là dữ liệu có khả năng phát hiện lỗi cấp làm tròn, không chỉ kiểm tra cộng số.
3. Ca X: cơ sở 1,00 kg, kết quả 1,00 kg. Ca Y: cơ sở 1,01 kg, kết quả 1,50 kg. Nếu X thành 1,50 kg thì hệ thống đã tăng một bước dù giá trị nằm đúng biên, trái định nghĩa làm tròn lên của R1. Hai ca này kiểm tra cả điểm biên và phần ngay phía trên biên.

### Đáp án Bài 3

**Tính ban đầu:**

- LT-A: thể tích 25 × 20 × 15 = 7.500 cm³; quy đổi 1,50 kg. Chọn lớn nhất giữa 1,26; 1,50; 0,50 là 1,50 kg; sau làm tròn vẫn **1,50 kg**.
- LT-B: thể tích 1.000 cm³; quy đổi 0,20 kg. Chọn lớn nhất giữa 0,35; 0,20; 0,50 là 0,50 kg; sau làm tròn **0,50 kg**.
- VD-LT1: **2,00 kg**.

**Truy vết:** cần số đo và đơn vị gốc, bộ số đo được xác nhận, mã sự kiện, thời điểm đo/nhận, tập kiện trong vận đơn, chính sách TC-A/R1 cùng thông số và các bước tính. Không chỉ lưu tổng 2,00 kg.

**Sự kiện vận hành:**

1. Gửi lại cùng sự kiện không tạo kết quả cộng dồn. Nếu nội dung khác dù trùng mã, phải xử lý xung đột.
2. Giao một phần cập nhật lần giao và trạng thái từng kiện, không tự đổi khối lượng vận chuyển đã chốt thành 1,50 kg.
3. Lệch COD cần đối soát tiền và bằng chứng thu/giao, không điều chỉnh kg khi chưa có căn cứ về số đo hoặc quy tắc.

**Bẫy kiểm thử:** tổng cơ sở 1,50 + 0,50 = 2,00 kg; làm tròn tổng vẫn 2,00 kg. Tình huống này **không phát hiện được** lỗi làm tròn sai cấp. Cần giữ thêm dữ liệu như K-A và K-B ở ví dụ VD-101A, nơi kết quả đúng 7,50 kg khác với cách cộng trước làm tròn là 7,00 kg.

### Đáp án Bài 4

BT4-A ban đầu có thể tích 6.000 cm³, quy đổi 1,20 kg, cơ sở 1,20 kg và tính cước 1,50 kg. BT4-B có quy đổi 0,20 kg, cơ sở tối thiểu 0,50 kg và tính cước 0,50 kg. E12 có thể tích 8.000 cm³, quy đổi 1,60 kg, cơ sở 1,60 kg và kết quả đề nghị 2,00 kg cho BT4-A.

| Mốc | BT4-A có hiệu lực | BT4-B có hiệu lực | Tổng có hiệu lực | Kết quả đề nghị chưa có hiệu lực |
|---|---:|---:|---:|---|
| Đã chốt 09:10, trước 09:20 | 1,50 kg từ E10 | 0,50 kg từ E11 | 2,00 kg | Chưa có |
| 09:22, chưa duyệt E12 | 1,50 kg từ E10 | 0,50 kg từ E11 | 2,00 kg | A = 2,00 kg; tổng giả định nếu được duyệt = 2,50 kg |
| Sau duyệt 09:30 | 2,00 kg từ E12 | 0,50 kg từ E11 | 2,50 kg | Đã trở thành kết quả điều chỉnh được duyệt |

E09 được lưu như khai báo đến muộn, không thay E10. E10 phát lại không cộng thêm kg hay tạo khoản cước mới. E12 chỉ có hiệu lực sau phê duyệt; giữ E10, E12, số đo và đơn vị gốc, thời điểm đo/nhận/duyệt, lý do đóng bao bì, người duyệt, quy tắc R1, tập kiện và liên kết phiếu gốc–điều chỉnh. Như vậy có thể giải thích mức tăng 0,50 kg mà không xóa lịch sử.

Bốn tiêu chí nghiệm thu mẫu:

1. **Given** E10 đã được kho xác nhận và chốt, **When** E09 có thời điểm đo cũ hơn đến lúc 09:20 và không được phép thay thế, **Then** giữ nguồn E10 và tổng 2,00 kg, đồng thời lưu E09 với cả hai thời điểm để tra cứu.
2. **Given** tác động E10 đã được ghi nhận, **When** cùng nguồn gửi lại cùng mã và nguyên nội dung, **Then** ghi nhận việc phát lại nhưng không tạo kết quả tính cước hay tác động thu thứ hai.
3. **Given** E12 là đề nghị sau chốt, **When** chưa phê duyệt thì giữ 2,00 kg; khi người có thẩm quyền phê duyệt lúc 09:30, **Then** lập kết quả điều chỉnh 2,50 kg, ghi mức tăng 0,50 kg và tham chiếu bản gốc. Không tự suy ra số tiền thu thêm.
4. **Given** tổng có hiệu lực là 2,50 kg và phân bổ COD của BT4-A là 300.000 đồng, **When** BT4-A giao thành công, BT4-B hẹn lại và thực thu 280.000 đồng, **Then** lưu kết quả từng kiện cùng bằng chứng, giữ 2,50 kg, mở đối soát thiếu 20.000 đồng theo bảng kê thu hộ; không chia lại COD theo kg.

COD thiếu `300.000 − 280.000 = 20.000 đồng`. Đây là chênh lệch giữa nghĩa vụ thu và số tiền ghi nhận, không phải bằng chứng về số đo sai. Muốn điều chỉnh cước bằng tiền còn phải có bảng giá, bên chịu phí và quy trình phê duyệt riêng.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao một trường tên “khối lượng” trên vận đơn không đủ giải thích căn cứ tính cước?
2. Hệ số 5.000 có đơn vị gì trong R1 và có thể mặc định dùng cho mọi dịch vụ không?
3. Tại sao không chọn số đo lớn nhất từng xuất hiện trong lịch sử làm đầu vào chính thức?
4. Một giá trị cơ sở đúng 0,50 kg có tăng thành 1,00 kg khi làm tròn lên bước 0,50 kg không? Vì sao?
5. Giao lại cùng kiện và tách kiện trước chốt khác nhau thế nào đối với tập kiện tính cước?
6. Nếu cùng mã sự kiện xuất hiện với hai bộ kích thước khác nhau thì có xử lý như phát lại nguyên vẹn không?
7. Tại sao chứng minh khối lượng tính cước tăng 1,00 kg chưa đủ kết luận số tiền COD cần tăng?

<details>
<summary>Đáp án gợi ý cho 7 câu hỏi tự kiểm tra</summary>

1. Trường đó không nói rõ là cân cả bì, quy đổi hay kết quả sau làm tròn, cũng không chỉ ra bộ số đo và phạm vi kiện. Cần các thành phần và phiên bản quy tắc để người đối soát tái hiện được kết quả.
2. Đơn vị là **cm³/kg**: lấy thể tích cm³ chia hệ số mới cho ra kg. Đây chỉ là hệ số giả định của R1; dịch vụ khác có thể dùng hệ số, giới hạn và cấp làm tròn khác nên phải tra chính sách được duyệt.
3. Số lớn nhất có thể thuộc bao gói cũ, sai đơn vị hoặc chưa được xác nhận. Chọn theo thẩm quyền và quan hệ thay thế của bộ đo có hiệu lực, không theo giá trị lớn nhất hoặc thứ tự nhận bản tin.
4. Không. `ceil(0,50 / 0,50) × 0,50 = 0,50 kg`; làm tròn lên giữ nguyên bội số đã đạt, không phải cộng thêm một bước vô điều kiện.
5. Giao lại chỉ thêm lần giao và bằng chứng, không sinh kiện vật lý mới hay tự đổi tổng đã chốt. Tách kiện tạo đơn vị bao gói mới, cần đo các kiện thay thế và kết thúc hiệu lực kiện cũ để không cộng trùng.
6. Không. Đây là xung đột định danh hoặc nội dung, phải giữ dấu vết và chuyển xác minh. Chỉ phát lại cùng nguồn, cùng mã, nguyên nội dung mới được xử lý như một tác động đã ghi nhận.
7. Kg mới chỉ là một đầu vào của cước, còn COD là nghĩa vụ thu hộ theo phân bổ được duyệt. Cần biết giá, phụ phí, bên chịu phí và cách thu đã thỏa thuận; không suy ra COD tăng theo tỷ lệ kg.

</details>

## Checklist nghiệm thu

- [ ] Phạm vi tính chỉ rõ đơn hàng, vận đơn/chặng, mã kiện có hiệu lực và không dùng lần giao như một kiện mới.
- [ ] Mỗi bộ đo được dùng có đủ cân cả bì, ba kích thước, đơn vị và cùng trạng thái đóng gói đã xác nhận.
- [ ] Đổi từng chiều về đơn vị của hệ số trước khi nhân; giữ lại số đo và đơn vị gốc để truy vết.
- [ ] Chọn được đúng dịch vụ, phiên bản và mốc hiệu lực; lưu thông số đủ để tính lại kết quả lịch sử.
- [ ] Thực hiện đúng phép chọn lớn hơn, mức tối thiểu và cấp làm tròn; ca VD-101A cho đúng 7,50 kg thay vì 7,00 kg.
- [ ] Kiểm thử giá trị đúng bội số và ngay trên bội số; 5,00 kg không bị nâng lên 5,50 kg, còn 5,01 kg cho 5,50 kg.
- [ ] Dữ liệu thiếu, không dương, sai đơn vị hoặc vượt giới hạn tiếp nhận bị chặn hoặc chuyển đúng ngoại lệ, không tự điền 0.
- [ ] Phát lại nguyên sự kiện không tăng kg hay khoản thu; cùng mã khác nội dung được giữ để xử lý xung đột.
- [ ] Bản tin ngoại tuyến đến muộn có cả thời điểm đo và nhận; không được tự thay bộ đo đã chốt bằng bản khai báo cũ.
- [ ] Cân lại sau chốt có phê duyệt và liên kết bản gốc–điều chỉnh; tách/gộp kiện loại bản hết hiệu lực khỏi tổng.
- [ ] Giao một phần lưu bằng chứng theo từng kiện, giữ tổng đúng phạm vi đã chốt; lệch COD được đối soát bằng tiền và không sửa kg để bù.
- [ ] Người có quyền có thể tra cứu bộ đo, nguồn, người duyệt và diễn giải phép tính; báo cáo không phát tán ảnh hoặc thông tin người nhận không cần thiết.

## Kết luận

Một kết quả khối lượng tính cước đáng tin cậy phải trả lời được: kiện nào, trạng thái đóng gói nào, bộ số đo nào, đơn vị nào, chính sách nào, chọn và làm tròn ở cấp nào, ai đã chốt và thay đổi bằng căn cứ gì. Khi giữ rõ các mối liên hệ đó, kho có thể cân đo nhất quán, bộ phận cước giải thích được chênh lệch và đối soát không phải sửa số liệu vật lý để bù lỗi giao hàng hay lệch COD.

## Tài liệu tham khảo

Các nguồn chính thức dưới đây dùng để tra khái niệm và chính sách theo đúng nhà cung cấp. Truy cập mục trợ giúp về khối lượng quy đổi/tính cước theo thị trường, dịch vụ và thời điểm áp dụng; không coi hệ số hoặc điều kiện của một hãng là quy tắc chung, cũng không coi R1 giả định trong bài là biểu cước thực tế.

- [DHL Express – trang chính thức](https://www.dhl.com/): Tra nội dung về volumetric weight và hướng dẫn cân đo kiện để đối chiếu khối lượng thực tế với khối lượng quy đổi trong dịch vụ cụ thể.
- [UPS – trang chính thức](https://www.ups.com/): Tra hướng dẫn dimensional weight, đo kiện và điều kiện dịch vụ để kiểm tra đơn vị, giới hạn kiện và quy tắc tính khối lượng được công bố tại thị trường áp dụng.
- [FedEx – trang chính thức](https://www.fedex.com/): Tra dimensional weight và hướng dẫn tính phí theo khối lượng để làm rõ vì sao phải gắn phép tính với dịch vụ và quy tắc làm tròn của hãng.
- [BIPM – The International System of Units, SI Brochure](https://www.bipm.org/en/publications/si-brochure): Tra đơn vị khối lượng, độ dài, tiền tố và cách biểu diễn đơn vị; dùng kiểm chứng bước chuẩn hóa trước khi tính thể tích và khối lượng quy đổi.
