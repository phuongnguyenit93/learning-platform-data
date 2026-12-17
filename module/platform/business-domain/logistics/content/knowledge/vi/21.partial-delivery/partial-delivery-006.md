# Tổng hợp trạng thái vận đơn khi các kiện có kết quả giao khác nhau

> **Trọng tâm bài học:** Tổng hợp vận đơn từ trạng thái đã được chấp nhận của từng kiện có hiệu lực, không lấy trạng thái của lần quét đến sau cùng làm kết quả chung. **Nguyên tắc cốt lõi:** Giữ riêng kết quả giao, nghĩa vụ xử lý logistics và đối soát COD; chỉ chốt vận đơn khi phạm vi kiện và bằng chứng cho phép kết luận.

## Mục tiêu học tập

- Phân biệt tác động của một sự kiện ở cấp đơn hàng, vận đơn, kiện hàng và lần giao.
- Tính các nhóm kiện và chọn đúng nhánh kết quả giao, cờ kết thúc khi có giao lại, hoàn hoặc ngoại lệ.
- Thiết kế quy tắc chấp nhận sự kiện quét trùng, cập nhật sai thứ tự và đồng bộ sau mất kết nối mà không làm sai kết quả tổng hợp.
- Đối chiếu POD, nhật ký bàn giao và bảng kê COD để tách thiếu thu khỏi thiếu bàn giao tiền.
- Viết đầu ra tổng hợp cùng tiêu chí nghiệm thu kiểm chứng được cho vận đơn nhiều kiện.

Một vận đơn có ba kiện: một kiện đã giao và có bằng chứng giao hàng hợp lệ, một kiện giao không thành công đang chờ hẹn lại, kiện còn lại đang hoàn về kho gửi. Nếu chỉ lấy sự kiện mới nhất để cập nhật vận đơn, vận đơn có thể lần lượt bị ghi thành “đã giao”, “giao thất bại” rồi “đang hoàn”. Cả ba nhãn đều che mất một phần sự thật.

Bài toán của BA logistics là xác định cách tổng hợp có thể giải thích được: kiện nào đã giao, kiện nào còn nghĩa vụ xử lý, kiện nào kết thúc mà không giao được và khi nào toàn bộ vận đơn được đóng. Tổng hợp phải dựa trên danh sách kiện và kết quả đã được xác nhận, không dựa vào việc trạng thái nào đến hệ thống sau cùng.

Các mã trạng thái trong bài là mô hình minh họa để đặc tả nghiệp vụ, không phải bộ mã dùng chung cho mọi doanh nghiệp. Mọi hàng hóa trong ví dụ là hàng thông thường, được phép vận chuyển.

## 1. Phân biệt bốn đối tượng trước khi tổng hợp

| Đối tượng | Ý nghĩa trong bài | Điều không được suy diễn |
|---|---|---|
| Đơn hàng | Yêu cầu mua hoặc thực hiện dịch vụ của khách hàng | Một vận đơn kết thúc không có nghĩa toàn bộ đơn hàng đã hoàn tất |
| Vận đơn | Đối tượng theo dõi một phạm vi vận chuyển và danh sách kiện đã xác định | Trạng thái vận đơn không phải trạng thái của kiện vừa được quét gần nhất |
| Kiện hàng | Đơn vị vật lý có mã riêng, được bàn giao, quét và xác nhận kết quả riêng | “Đã giao một kiện” không đồng nghĩa “đã giao mọi kiện trong vận đơn” |
| Lần giao | Một lần nhân viên giao hàng thực hiện việc giao cho người nhận | Một lần giao thất bại không nhất thiết là kết quả cuối cùng của kiện |

Trong mô hình này, một đơn hàng có thể có nhiều vận đơn; một vận đơn có nhiều kiện; một kiện có nhiều lần giao. Mỗi sự kiện phải chỉ rõ nó tác động vào cấp nào.

Ví dụ, đơn `DH-240` được chia thành hai vận đơn. `VD-240-A` gồm ba kiện, `VD-240-B` gồm một kiện. `VD-240-A` giao đủ ba kiện chỉ xác nhận kết quả của vận đơn A. Trạng thái đơn hàng còn phải xem vận đơn B và các nghĩa vụ khác của đơn.

**Ranh giới “giao một phần” trong bài:** một số kiện của vận đơn đã giao, một số kiện chưa giao hoặc không giao được. Nếu doanh nghiệp cho phép mở một kiện và giao một phần số lượng bên trong, BA phải đặc tả thêm kết quả ở cấp dòng hàng hoặc số lượng. Không được gọi cả kiện là đã giao chỉ vì người nhận giữ một phần hàng bên trong.

## 2. Bắt đầu từ danh sách kiện có hiệu lực

### 2.1. Mẫu số không được thay đổi âm thầm

Tỷ lệ giao và trạng thái vận đơn chỉ có nghĩa khi biết chính xác vận đơn phải xử lý bao nhiêu kiện.

Một bản tổng hợp cần tham chiếu ít nhất:

- Mã vận đơn và phiên bản danh sách kiện.
- Các mã kiện thuộc phạm vi có hiệu lực.
- Các kiện bị loại khỏi phạm vi cùng lý do, người phê duyệt và thời điểm hiệu lực.
- Quan hệ kiện gốc, kiện thay thế hoặc kiện con nếu có chia, đóng lại kiện.
- Trạng thái danh sách kiện: đã xác nhận đầy đủ hay còn chờ đối soát.

Giả sử vận đơn có `K1`, `K2`, `K3`. Việc chưa nhận được sự kiện nào của `K3` không cho phép hệ thống chỉ tính `K1` và `K2`. Nếu hai kiện này đã giao, kết quả đúng vẫn là **2/3 kiện đã giao**, không phải 2/2.

### 2.2. Hủy, chia hoặc thay kiện cần một nghiệp vụ riêng

Trong chính sách minh họa của bài:

- Kiện được hủy hợp lệ trước khi bên vận chuyển nhận trách nhiệm có thể được loại khỏi số kiện cần thực hiện. Lịch sử vẫn lưu kiện đó.
- Sau khi đã nhận trách nhiệm, yêu cầu dừng giao không làm kiện biến mất. Kiện vẫn phải đi qua quy trình giữ hàng, hoàn hàng hoặc xử lý ngoại lệ tương ứng.
- Kiện gốc được thay bằng các kiện con chỉ ngừng được tính như một đơn vị thực hiện khi quan hệ thay thế đã được xác nhận. Không đồng thời cộng kiện gốc và các kiện con.
- Mỗi kiện đang có hiệu lực chỉ thuộc một phạm vi tổng hợp tại cùng thời điểm nghiệp vụ. Chuyển sang vận đơn khác phải có dấu vết chuyển trách nhiệm, không chỉ sửa mã cha.

Ví dụ, danh sách ban đầu có ba kiện; một kiện được hủy hợp lệ trước nhận hàng. Hiển thị cần cho biết “2/2 kiện có hiệu lực đã giao; 1 kiện hủy trước nhận hàng”, không chỉ ghi “3 kiện đã xử lý thành công”. Hủy không phải giao thành công.

Nếu việc chia kiện hoặc thay đổi danh sách còn treo, hệ thống có thể hiển thị kết quả đã biết nhưng phải đánh dấu **chưa đủ điều kiện tổng hợp cuối**.

## 3. Chuẩn hóa kết quả từng kiện trước khi cộng lên vận đơn

### 3.1. Không cộng trực tiếp mọi mã quét

Nhật ký có thể chứa nhiều bản ghi cho cùng một kiện: nhận tại kho, xuất kho, bàn giao cho nhân viên giao, giao không thành công, hẹn lại, giao thành công. Tổng hợp vận đơn không đếm số bản ghi “thành công” hoặc đếm số lần giao. Nó đếm **kiện có kết quả hiện hành đã được chấp nhận**.

Cần phân biệt:

1. **Sự kiện thô:** điều thiết bị hoặc đối tác gửi lên.
2. **Sự kiện đã được chấp nhận:** sự kiện đúng kiện, đúng quyền, qua kiểm tra nghiệp vụ và có bằng chứng cần thiết.
3. **Trạng thái chuẩn của kiện:** kết quả rút ra từ các sự kiện đã được chấp nhận.
4. **Trạng thái tổng hợp vận đơn:** kết quả tính từ trạng thái chuẩn của toàn bộ kiện có hiệu lực.

### 3.2. Sáu nhóm loại trừ nhau tại một thời điểm tổng hợp

| Nhóm | Ý nghĩa | Ví dụ trạng thái chi tiết | Đã kết thúc trách nhiệm xử lý kiện trong luồng này? |
|---|---|---|---|
| `P` | Còn xử lý theo luồng giao hoặc chưa có kết quả cuối | Chờ nhận hàng, đang trung chuyển, đang giao, hẹn giao lại, giữ hàng chờ quyết định | Chưa |
| `D` | Đã giao được xác nhận | Giao thành công có POD hợp lệ gắn với đúng mã kiện | Có, đối với nghĩa vụ giao kiện |
| `T` | Đang hoàn | Đã có quyết định hoàn nhưng chưa xác nhận nhận hoàn tại điểm đích quy định | Chưa |
| `R` | Đã hoàn được xác nhận | Bên nhận hoàn đã nhận đúng kiện theo chứng từ hoặc quét nhận hợp lệ | Có |
| `E` | Ngoại lệ chưa được giải quyết | Đang xác minh mất kiện, hư hỏng chờ quyết định, tranh chấp bằng chứng giao | Chưa |
| `X` | Kết thúc không giao được theo quyết định xử lý ngoại lệ | Mất kiện đã được xác nhận và được phép đóng theo quy trình nội bộ | Có, nhưng không phải giao thành công |

POD là bằng chứng giao hàng, chẳng hạn xác nhận nhận hàng hoặc chứng từ giao được doanh nghiệp chấp nhận. Có ảnh không tự động đồng nghĩa POD hợp lệ: ảnh phải liên kết được với kiện và đáp ứng quy tắc xác nhận của luồng giao đó.

Quyết định chuyển `E` sang `X` cần nêu rõ thẩm quyền và điều kiện đóng. Việc kiện đã được tìm kiếm nhiều ngày hoặc quá hạn giao không đủ để tự chuyển thành kết quả cuối. Việc đóng xử lý logistics cũng không mặc nhiên xác nhận bồi thường hay tiền thu hộ đã được giải quyết.

Một kiện chỉ nằm trong một nhóm tại cùng thời điểm. Trạng thái chi tiết và lý do vẫn phải giữ để điều phối. Ví dụ, “người nhận hẹn lại” và “không liên lạc được” cùng thuộc `P` nhưng có bước xử lý tiếp khác nhau.

### 3.3. Những ánh xạ dễ sai

| Tình huống | Cách ghi nhận đúng | Cách ghi nhận sai |
|---|---|---|
| Một lần giao không thành công, còn được giao lại | `P`, kèm kết quả lần giao và lịch tiếp theo | Chuyển ngay sang kết thúc không giao được |
| Nhân viên đã mang kiện về trạm nhưng chưa có quyết định hoàn | Trạng thái giữ tại trạm thuộc `P`, trừ khi có ngoại lệ cần xác minh | Tự coi là đang hoàn về người gửi |
| Có quyết định hoàn, kiện đang đi trên tuyến hoàn | `T` | `R` chỉ vì đã quét xuất hoàn |
| Đã nhận hoàn và đối soát đúng mã kiện | `R` | Gộp vào số kiện giao thành công |
| Có thông báo nghi mất kiện | `E` theo quy tắc xác minh | `X` ngay khi phát hiện thiếu quét |
| Kiện nằm trong danh sách nhưng chưa có nhật ký quét | Giữ kiện trong phạm vi; trạng thái chưa xác nhận, cảnh báo thiếu dữ liệu | Xóa khỏi mẫu số |
| Mã trạng thái đối tác chưa có ánh xạ được duyệt | Không áp dụng chuyển trạng thái; giữ trạng thái đã chấp nhận gần nhất và cảnh báo | Đoán mã đó tương đương giao thành công |

Một kiện được giao thành công rồi phát sinh yêu cầu trả hàng sau giao thường mở một luồng logistics ngược có liên kết. Không tự xóa sự thật “đã giao” khỏi vận đơn gốc. Cần phân biệt việc trả hàng mới với việc sửa một xác nhận giao vốn bị ghi sai.

## 4. Tách kết quả giao khỏi trạng thái xử lý và tiền thu hộ

Một nhãn duy nhất thường không đủ để vận hành. “Giao một phần” trả lời đã giao được bao nhiêu, nhưng chưa cho biết còn tiếp tục xử lý hay đã kết thúc. “Đã kết thúc” cũng chưa cho biết có giao thành công hay không.

Có thể đặc tả đầu ra theo các chiều sau:

| Chiều thông tin | Câu hỏi cần trả lời | Ví dụ |
|---|---|---|
| Kết quả giao | Có bao nhiêu kiện đã giao? | Chưa giao; giao một phần; giao đủ |
| Tình trạng xử lý logistics | Còn kiện cần xử lý không? | Đang xử lý; đã kết thúc; chờ đối soát dữ liệu |
| Cơ cấu kết quả | Những kiện còn lại đang ở đâu, kết thúc thế nào? | 1 đang giao lại, 1 đang hoàn; hoặc 2 đã hoàn |
| Trạng thái COD | Thu đúng và bàn giao tiền đến đâu? | Đã thu một phần; lệch thu; chờ bàn giao; đã đối soát |
| Chất lượng dữ liệu | Kết luận có đủ cơ sở không? | Đủ dữ liệu; thiếu POD; chưa xác nhận danh sách kiện |

Vì vậy, vận đơn có thể đồng thời là:

> Giao một phần: 1/3 kiện. Logistics đã kết thúc: 2 kiện đã hoàn. COD còn chờ bàn giao 300.000 đồng.

Ba mệnh đề này không mâu thuẫn. Không được ép COD “đã đối soát” chỉ vì mọi kiện đã có kết quả cuối, hoặc đổi kết quả giao thành thất bại chỉ vì tiền chưa được nộp về.

## 5. Quy tắc tổng hợp có thể kiểm chứng

### 5.1. Các biến đếm

Với danh sách kiện có hiệu lực đã xác nhận tại thời điểm tính:

```text
N = số kiện có hiệu lực
P = số kiện còn xử lý theo luồng giao/chờ kết quả
D = số kiện đã giao được xác nhận
T = số kiện đang hoàn
R = số kiện đã hoàn được xác nhận
E = số kiện ngoại lệ chưa giải quyết
X = số kiện ngoại lệ đã được phép kết thúc không giao được

N = P + D + T + R + E + X
O = P + T + E                  # số kiện còn mở
F = D + R + X                  # số kiện đã có kết quả cuối
N = O + F
```

Các đẳng thức chỉ đúng khi mỗi kiện được xếp vào đúng một nhóm. Nếu tổng nhóm khác `N`, đó là lỗi dữ liệu hoặc lỗi quy tắc, không phải một trạng thái kinh doanh mới.

Tỷ lệ giao theo số kiện là `D/N` khi `N > 0`. Đây không phải tỷ lệ giao theo số lượng sản phẩm, giá trị hàng hoặc tiền COD. Ba loại tỷ lệ đó cần định nghĩa riêng.

### 5.2. Điều kiện dữ liệu trước khi ra kết luận cuối

Trước khi chốt trạng thái tổng hợp, phải xác nhận:

- Danh sách kiện đúng phiên bản và không còn thay đổi phạm vi chưa giải quyết.
- Tất cả kiện được tính một lần và thuộc vận đơn tương ứng.
- Không còn mâu thuẫn bằng chứng có khả năng làm thay đổi kết quả cuối, như cùng kiện có xác nhận đã giao và xác nhận đã hoàn chưa được phân xử.
- Các kiện `D`, `R`, `X` đáp ứng điều kiện bằng chứng và thẩm quyền đã định nghĩa.

Nếu chưa đạt, hiển thị **chờ đối soát dữ liệu**, kèm các kết quả đã biết và nguyên nhân. Không tự đổi mọi kiện thành chưa giao và cũng không công bố một trạng thái đóng chắc chắn.

Ví dụ, có hai xác nhận giao hợp lệ trên danh sách tạm ba kiện nhưng chưa xác định việc thay `K3` bằng `K3A`, `K3B`. Hiển thị “2 kiện đã xác nhận giao; danh sách kiện đang đối soát” tốt hơn một tỷ lệ giao thiếu mẫu số đáng tin cậy.

### 5.3. Bảng quyết định khi dữ liệu đã đủ điều kiện

| Điều kiện | Kết quả giao | Tình trạng logistics | Nhãn tổng hợp gợi ý |
|---|---|---|---|
| `N > 0`, `D = N` | Giao đủ | Đã kết thúc | Giao đủ |
| `0 < D < N`, `O > 0` | Giao một phần | Đang xử lý | Giao một phần — còn kiện đang xử lý |
| `0 < D < N`, `O = 0` | Giao một phần | Đã kết thúc | Kết thúc — giao một phần |
| `D = 0`, `O > 0` | Chưa giao | Đang xử lý | Chưa giao — còn kiện đang xử lý |
| `N > 0`, `D = 0`, `O = 0` | Không giao được kiện nào | Đã kết thúc | Kết thúc — không giao được |

Các nhánh loại trừ nhau. Hai nhánh “đã kết thúc” cuối không được ánh xạ sang mã “giao thành công”. Nếu tích hợp chỉ chấp nhận một trường trạng thái, phải thống nhất mã riêng cho kết thúc giao một phần và kết thúc không giao được, hoặc truyền thêm trường kết quả bổ sung. Không được bỏ mất sự khác biệt để phù hợp với danh sách mã quá ngắn của một hệ thống.

**Trường hợp `N = 0`:** chỉ gắn nhãn “đã hủy trước nhận hàng” nếu toàn bộ phạm vi đã được hủy hợp lệ và còn lịch sử chứng minh. Nếu không có căn cứ đó, đánh dấu danh sách kiện không hợp lệ/chưa đầy đủ. Không tính tỷ lệ `0/0` và không áp dụng quy tắc “mọi kiện đều đã giao” cho tập rỗng.

### 5.4. Nhãn phụ không thay thế kết quả chính

Các cờ điều phối có thể cùng tồn tại:

- `T > 0`: còn kiện đang hoàn.
- `E > 0`: còn ngoại lệ cần xử lý.
- Có kiện `P` đang giữ hàng: chờ quyết định hoặc chờ lịch giao.
- Có kiện quá hạn xử lý: cảnh báo SLA theo quy tắc riêng.

Với một kiện đã giao, một kiện đang hoàn và một kiện đang xác minh hư hỏng, giao diện nên thể hiện đầy đủ cơ cấu `D=1, T=1, E=1`. Chỉ hiển thị “đang hoàn” sẽ khiến điều phối bỏ sót kiện hư hỏng. Nếu giao diện buộc có nhãn ưu tiên, thứ tự ưu tiên chỉ phục vụ hiển thị; nó không được xóa các cờ khác hay thay đổi các biến đếm.

## 6. Ví dụ hoàn chỉnh: ba kiện có kết quả khác nhau

### 6.1. Dữ kiện và chính sách của ví dụ

Vận đơn `VD-240-A` có danh sách đã xác nhận gồm `K1`, `K2`, `K3`, không có kiện hủy hoặc thay thế. Doanh nghiệp cho phép giao từng kiện và phân bổ COD trước theo từng kiện:

| Kiện | COD phải thu khi giao thành công | Kết quả sau lần giao đầu |
|---|---:|---|
| `K1` | 300.000 đồng | Đã giao; POD hợp lệ ghi rõ `K1`; thu 300.000 đồng |
| `K2` | 400.000 đồng | Người nhận hẹn lại; còn được giao lần tiếp theo |
| `K3` | 200.000 đồng | Người nhận từ chối; đã có quyết định hoàn, chưa nhận hoàn |
| **Tổng ban đầu** | **900.000 đồng** | |

Chính sách này chỉ là dữ kiện minh họa. Nếu thực tế thu COD toàn vận đơn ở kiện cuối hoặc phân bổ theo một cách khác, BA phải thay quy tắc tiền tương ứng, không được mặc định chia đều.

### 6.2. Diễn biến và kết quả tổng hợp

| Mốc nghiệp vụ | Thay đổi được chấp nhận | Cơ cấu kiện sau thay đổi | Kết luận vận đơn |
|---|---|---|---|
| A | Nhận đủ ba kiện vào mạng vận chuyển | `P=3`, `D=T=R=E=X=0` | Chưa giao; đang xử lý 3 kiện |
| B | `K1` giao thành công | `D=1, P=2` | Giao một phần 1/3; còn 2 kiện xử lý |
| C | Lần giao của `K2` thất bại, hẹn lại | `D=1, P=2` | Không đổi kết quả tổng hợp; chi tiết `K2` thay đổi |
| D | Chấp nhận quyết định hoàn `K3` | `D=1, P=1, T=1` | Giao một phần; 1 kiện giao lại, 1 kiện đang hoàn |
| E | Điểm nhận hoàn xác nhận `K3` | `D=1, P=1, R=1` | Giao một phần; vẫn chưa kết thúc vì `K2` còn mở |
| F | `K2` giao thành công, thu 400.000 đồng | `D=2, R=1`, `O=0` | Kết thúc — giao một phần 2/3 |

Tại mốc F:

- Hai kiện giao thành công; một kiện đã hoàn.
- Không còn kiện cần xử lý logistics trong phạm vi này.
- Vận đơn không phải “giao đủ” và không phải “hoàn toàn bộ”.
- COD phát sinh phải thu theo hai kiện đã giao là 700.000 đồng. Phần 200.000 đồng của `K3` không trở thành khoản thiếu thu, vì kiện này không được giao theo chính sách của ví dụ. Nó được ghi nhận là phần COD không phát sinh nghĩa vụ thu do hoàn hàng.
- Việc nhân viên đã thu 700.000 đồng chưa chứng minh đã bàn giao đủ 700.000 đồng cho đơn vị nhận tiền.

Nếu `K2` cũng được hoàn và xác nhận nhận hoàn, cơ cấu cuối là `D=1, R=2`. Nhãn vẫn là “kết thúc — giao một phần”, nhưng tỷ lệ là 1/3. Không cộng hai nhánh giả định này thành một ca duy nhất.

### 6.3. Vì sao lần giao mới không làm mất kết quả cũ?

Sau khi `K1` đã giao, kết quả giao thất bại của `K2` không đảo `K1` về chưa giao. Sau khi `K3` đã hoàn, một bản ghi giao thất bại cũ của chính `K3` đến muộn không tự đảo nó về đang giao. Tổng hợp được tính lại từ trạng thái hiện hành từng kiện, không từ tên trạng thái của sự kiện vừa đến.

### 6.4. Sản phẩm mẫu bàn giao cho đội triển khai và kiểm thử

Bản đặc tả sau là đầu ra hoàn chỉnh tại mốc F, sử dụng đúng nhánh `K2` đã giao; không cộng với nhánh giả định `K2` hoàn hàng.

| Thành phần đầu ra | Giá trị và căn cứ phải tra được |
|---|---|
| Phạm vi | `VD-240-A`; danh sách kiện phiên bản 1 đã xác nhận: `K1, K2, K3`; không có hủy hoặc thay thế |
| Chi tiết từng kiện | `K1=D`, POD hợp lệ cho `K1`, thu 300.000 đồng; `K2=D`, POD hợp lệ cho `K2`, thu 400.000 đồng; `K3=R`, có xác nhận nhận hoàn đúng `K3` |
| Kiểm tra đếm | `N=3, D=2, R=1, P=T=E=X=0, O=0, F=3`; tổng nhóm bằng 3 |
| Kết quả giao | `KET_THUC_GIAO_MOT_PHAN`; hiển thị “Đã giao 2/3 kiện; 1 kiện đã hoàn” |
| Logistics | Đã kết thúc trong phạm vi vận đơn; không kết luận thay trạng thái đơn `DH-240` hoặc vận đơn `VD-240-B` |
| COD | Phải thu đã phát sinh 700.000 đồng; đã thu 700.000 đồng; lệch thu 0; 200.000 đồng không phát sinh phải thu do `K3` hoàn. Chưa có dữ liệu xác nhận bàn giao trong ca này nên chưa kết luận đã đối soát hoặc tự tính lệch bàn giao |
| Dấu vết công bố | Lưu phiên bản tổng hợp và thời điểm hiệu lực của mốc F, tham chiếu danh sách kiện, sự kiện được chấp nhận, POD và xác nhận nhận hoàn; không công bố bản tổng hợp cũ đè lên bản này |

Ba quyết định thiết kế cần được ghi kèm sản phẩm:

1. **Đếm theo mã kiện có hiệu lực:** mẫu số là 3 và mỗi kiện chỉ vào một nhóm, vì số lần quét hay số lần giao không phản ánh số đơn vị vật lý đã xử lý.
2. **Tách các chiều kết quả:** giao 2/3 vẫn có thể kết thúc logistics, vì kiện còn lại đã hoàn; tình trạng tiền cần bảng kê riêng nên không được “đóng theo” kiện.
3. **Truy nguyên đến bằng chứng và phiên bản:** `D` và `R` cần chứng từ đúng phạm vi; phiên bản tổng hợp ngăn bản tính dựa trên dữ liệu cũ làm mất kết quả đã được xác nhận.

Tiêu chí nghiệm thu trực tiếp của sản phẩm:

- **Given** danh sách ba kiện đã xác nhận và các bằng chứng tại mốc F, **When** tổng hợp, **Then** trả đúng toàn bộ số đếm, nhãn kết thúc giao một phần và phần COD nêu trong bảng, không ghi giao đủ.
- **Given** mốc F đã công bố, **When** nhận lại sự kiện giao `K1` cùng khóa và cùng nội dung, **Then** vẫn là hai kiện đã giao và 700.000 đồng đã thu; không sinh thêm khoản thu hay thông báo thay đổi giả.
- **Given** `K2` đã giao ở lần thứ hai, **When** bản thất bại của lần thứ nhất đến muộn, **Then** chỉ bổ sung lịch sử lần thứ nhất và giữ `K2=D`.

**Nhánh ngoại lệ:** nếu POD của `K2` bị tranh chấp có căn cứ và cần phân xử, không tiếp tục khẳng định vận đơn đã đóng chắc chắn. Theo quy tắc của bài, đưa `K2` vào `E`, thể hiện `D=1, R=1, E=1, O=1` và cờ chờ đối soát; lưu liên kết với kết quả đã công bố. Chỉ khi có quyết định hợp lệ mới chốt kết quả kế tiếp; nếu hủy xác nhận giao và yêu cầu giao lại thì `K2` về `P`. Đồng thời mở đối soát khoản thu liên quan, không tự xóa khoản tiền đã thực thu hay tự hoàn tiền chỉ vì đổi trạng thái kiện.

## 7. Nhật ký quét mã, POD và thứ tự cập nhật

### 7.1. Dữ liệu sự kiện tối thiểu để phân xử

| Trường | Vai trò nghiệp vụ |
|---|---|
| Mã sự kiện hoặc khóa chống trùng của nguồn | Nhận diện bản gửi lặp |
| Nguồn, mã vận đơn, mã kiện | Xác định đối tượng chịu tác động |
| Mã lần giao hoặc lần bàn giao | Tránh nhập nhằng giữa các lần thực hiện |
| Loại sự kiện và mã lý do | Phân biệt giao thất bại, giữ hàng, chuyển hoàn, nhận hoàn |
| Thời điểm xảy ra và thời điểm hệ thống nhận | Phân biệt tiến trình thực tế với độ trễ đồng bộ |
| Người/đơn vị thực hiện, điểm quét, bên nhận bàn giao | Xác minh quyền cập nhật và chuỗi trách nhiệm |
| Tham chiếu POD hoặc chứng từ nhận hoàn | Chứng minh kết quả cuối của đúng kiện |
| Tham chiếu chứng từ thu COD, số tiền, đơn vị tiền | Đối soát tiền mà không suy từ trạng thái giao |
| Liên kết sự kiện sửa/hủy, lý do và phê duyệt nếu có | Hiệu chỉnh có kiểm soát, không xóa dấu vết |

Không phải mọi nguồn đều có đầy đủ dữ liệu ngay. Đặc tả cần chỉ rõ trường nào bắt buộc để ghi nhận sự kiện tạm, trường nào bắt buộc để chấp nhận kết quả cuối. Chẳng hạn, có thể nhận thông báo “đã giao” từ thiết bị nhưng chưa chuyển kiện sang `D` nếu POD bắt buộc chưa đến.

### 7.2. Quét trùng không làm tăng số kiện hoặc số tiền

Nếu bản ghi giao thành công của `K1` được gửi ba lần do mất kết nối, kết quả vẫn là một kiện `D`, không phải ba lượt giao thành công. Thử lại gửi chứng từ thu tiền cũng không được tạo thêm khoản thu mới.

Khóa chống trùng phải được thống nhất với từng nguồn. Nếu hai sự kiện có mã khác nhau nhưng cùng phản ánh một lần giao, cần nhận diện khả năng trùng nghiệp vụ để đối soát. Không chỉ xóa mọi bản ghi cùng kiện và cùng ngày, vì một ngày có thể có hai lần giao hợp lệ.

Quy tắc chấp nhận nên nói rõ:

> Gửi lại cùng sự kiện không làm thay đổi kết quả tổng hợp sau lần chấp nhận đầu tiên; nếu dữ liệu cùng mã sự kiện khác nội dung, tạo cảnh báo xung đột thay vì âm thầm ghi đè.

### 7.3. Bản ghi đến muộn không mặc nhiên thắng

Giả sử `K2` đã giao thành công trong lần giao thứ hai. Sau đó hệ thống mới nhận nhật ký thất bại của lần giao thứ nhất. Bản ghi muộn được lưu vào lịch sử lần giao thứ nhất nhưng không hạ trạng thái hiện hành của kiện.

Cũng không đủ an toàn nếu chỉ sắp xếp bằng giờ trên thiết bị: đồng hồ có thể sai hoặc thiếu thông tin thứ tự. Cần xét mã lần giao, chuỗi bàn giao, phiên bản và quy tắc chuyển trạng thái được chấp thuận. Khi chưa xác định được quan hệ trước sau, chuyển sang đối soát thay vì tự chọn một bản ghi.

Ngược lại, một hiệu chỉnh hợp lệ có thể làm số kiện đã giao giảm. Ví dụ, nhân viên xác nhận nhầm `K1` thay vì `K2`; sau điều tra, người có thẩm quyền hủy hiệu lực xác nhận của `K1`. Phải giữ sự kiện gốc, quyết định hiệu chỉnh và tính lại cả hai kiện liên quan. Không đặt quy tắc tuyệt đối rằng “số kiện đã giao chỉ được tăng”.

### 7.4. Mất kết nối: không biến thiếu dữ liệu thành thất bại

Khi thiết bị giao hàng mất kết nối:

- Thời điểm xảy ra nghiệp vụ có thể sớm hơn nhiều so với thời điểm nhận dữ liệu.
- Kết quả tại trung tâm chỉ phản ánh dữ liệu đã được xác nhận đến thời điểm hiển thị.
- Thiếu bản tin giao thành công không có nghĩa đã giao thất bại.
- Mốc đóng vận đơn cần chờ các dữ kiện bắt buộc theo chính sách đồng bộ và đối soát.

Nếu đã biết thiết bị còn dữ liệu chưa đồng bộ có thể làm thay đổi kết quả, hiển thị cờ chờ đồng bộ hoặc chờ đối soát. Không tự tạo POD và không đóng một kiện chỉ bằng việc hết thời gian chờ. Nếu không có bằng chứng thiếu dữ liệu, hệ thống vẫn phải nêu rõ bản tổng hợp có hiệu lực theo dữ liệu đã nhận, không hứa đó là trạng thái thời gian thực tuyệt đối.

### 7.5. Một POD có thể bao phủ nhiều kiện, nhưng phải chỉ rõ phạm vi

Một chứng từ ký nhận cho cả ba kiện chỉ hợp lệ để ghi `D=3` khi chứng từ xác định rõ danh sách ba kiện và đáp ứng quy tắc nghiệp vụ. Nếu chứng từ chỉ tham chiếu vận đơn, còn thực tế giao từng phần, BA phải yêu cầu cách xác định các kiện thực nhận.

Không nhân bản một ảnh của `K1` thành ba bằng chứng độc lập. Khi người nhận chỉ nhận hai trên ba kiện, POD phải thể hiện hai kiện đã nhận và kiện chưa nhận hoặc có chứng từ liên quan đủ để đối soát phạm vi.

## 8. Tổng hợp COD song song, không suy diễn từ số kiện

### 8.1. Ba số tiền có ý nghĩa khác nhau

Với chính sách thu tiền theo kiện trong ví dụ:

```text
COD_phai_thu_da_phat_sinh
  = tổng COD được duyệt của các kiện đã giao làm phát sinh nghĩa vụ thu

COD_da_thu
  = tổng khoản thu hợp lệ, đã loại bản trùng và xét các hiệu chỉnh hợp lệ

Lech_thu = COD_da_thu - COD_phai_thu_da_phat_sinh

COD_phai_ban_giao
  = số tiền phải nộp theo bảng kê và các điều chỉnh được duyệt

Lech_ban_giao = COD_da_nhan_ban_giao - COD_phai_ban_giao
```

Tiền được quản lý theo từng đơn vị tiền tệ. Không cộng trực tiếp các đồng tiền khác nhau. Phí vận chuyển, khoản thu hộ khác hoặc khoản điều chỉnh chỉ được cộng/trừ khi đã có quy tắc và chứng từ tương ứng.

Tại mốc F của ví dụ, nếu nhân viên chỉ thu 650.000 đồng trong khi nghĩa vụ là 700.000 đồng thì `Lech_thu = -50.000 đồng`. Hai kiện vẫn có thể có bằng chứng giao vật lý, nhưng xuất hiện ngoại lệ thiếu thu. Không tự đổi số kiện đã giao từ hai xuống một để làm khớp tiền.

Nếu nhân viên thu đủ 700.000 đồng nhưng bảng kê bàn giao mới xác nhận 650.000 đồng thì đó là lệch bàn giao 50.000 đồng, không phải thiếu thu từ người nhận. Hai nguyên nhân cần người xử lý và chứng từ khác nhau.

### 8.2. Các câu hỏi BA phải chốt với vận hành và bộ phận tiền

- Cho phép giao một phần thì COD phân bổ trước theo kiện, theo dòng hàng hay chỉ thu khi đủ toàn bộ vận đơn?
- Kiện giao lại dùng số tiền đã được duyệt ở phiên bản nào? Ai được thay đổi?
- Điều kiện xác nhận giao có bắt buộc chứng từ thu tiền hợp lệ hay được ghi nhận giao vật lý kèm ngoại lệ tiền?
- Khi khách từ chối một kiện, khoản phải thu và thông báo cho khách thay đổi ra sao?
- Bảng kê ghi theo vận đơn nhưng thu theo kiện thì đối chiếu chi tiết bằng khóa nào?
- Một khoản thanh toán bao phủ nhiều kiện hoặc nhiều vận đơn được phân bổ ra sao để không đếm hai lần?

Nếu chưa có câu trả lời, không suy COD bằng `tổng COD × tỷ lệ kiện đã giao`. Kiện có thể khác nhau rất nhiều về giá trị.

## 9. Luồng xử lý tổng hợp cho đặc tả nghiệp vụ

Luồng dưới đây diễn tả thứ tự trách nhiệm; không yêu cầu một công nghệ cụ thể:

```mermaid
flowchart TD
    A["Nhận sự kiện: nguồn, kiện, vận đơn, lần thực hiện"] --> B["Kiểm tra trùng, quyền, phạm vi và bằng chứng"]
    B --> C{"Đủ điều kiện tác động trạng thái?"}
    C -- "Không" --> D["Lưu lý do chờ bổ sung hoặc từ chối; giữ trạng thái đã chấp nhận"]
    C -- "Có" --> E["Xác lập trạng thái hiện hành của kiện"]
    D --> F["Lấy ảnh chụp nhất quán của danh sách kiện và trạng thái"]
    E --> F
    F --> G{"Đủ căn cứ tổng hợp cuối?"}
    G -- "Không" --> H["Hiển thị tạm: chờ đồng bộ hoặc đối soát cùng kết quả đã biết"]
    G -- "Có" --> I["Kiểm tra N: xử lý tập rỗng hoặc đếm P D T R E X"]
    I --> J["Chọn kết quả giao và cờ kết thúc"]
    H --> K["Tính hoặc đối soát COD theo chính sách riêng"]
    J --> K
    K --> L["Lưu phiên bản cùng căn cứ; công bố thay đổi hợp lệ"]
```

Mã giả minh họa:

```text
aggregate(waybill_snapshot):
    if snapshot.manifest_not_confirmed or snapshot.has_blocking_conflict:
        return provisional_summary("CHO_DOI_SOAT_DU_LIEU", known_facts)

    packages = snapshot.effective_packages
    N = count(packages)

    if N == 0:
        if snapshot.all_scope_cancelled_before_acceptance:
            return summary("DA_HUY_TRUOC_NHAN_HANG", no_delivery_ratio)
        return provisional_summary("DANH_SACH_KIEN_KHONG_HOP_LE", known_facts)

    counts = group_once_by_accepted_package_state(packages)
    require sum(counts) == N
    D = counts.D
    O = counts.P + counts.T + counts.E

    if D == N:
        label = "GIAO_DU"
    else if D > 0 and O > 0:
        label = "GIAO_MOT_PHAN_DANG_XU_LY"
    else if D > 0:
        label = "KET_THUC_GIAO_MOT_PHAN"
    else if O > 0:
        label = "CHUA_GIAO_DANG_XU_LY"
    else:
        label = "KET_THUC_KHONG_GIAO_DUOC"

    return summary(label, counts, separate_cod_summary, snapshot.version)
```

“Ảnh chụp nhất quán” có ý nghĩa vận hành cụ thể. Nếu hai kiện cùng được xác nhận giao gần nhau, không được để bản tính cũ ghi đè bản mới làm số kiện đã giao từ 2 tụt về 1. Cần lưu phiên bản tính hoặc căn cứ tương đương để nhận diện bản tổng hợp cũ. Đây là yêu cầu bảo toàn kết quả nghiệp vụ, không nhất thiết là yêu cầu sử dụng một cơ sở dữ liệu hay kiến trúc nhất định.

Khi chỉ thay lý do hẹn lại mà vẫn ở cùng nhóm `P`, chi tiết kiện được cập nhật nhưng nhãn vận đơn có thể không đổi. Ngược lại, `T` chuyển sang `R` có thể làm `O` về 0 và đóng vận đơn dù số kiện giao thành công không tăng.

## 10. Thông tin cần thấy trên màn hình và qua tích hợp

Một màn hình điều phối hữu ích cần trả lời được “còn việc gì phải làm”, không chỉ hiển thị phần trăm:

- Nhãn kết quả giao và tình trạng logistics.
- Tổng số kiện có hiệu lực, số đã giao, còn xử lý, đang hoàn, đã hoàn, ngoại lệ.
- Danh sách từng kiện với kết quả cuối hoặc bước cần làm tiếp.
- Cờ thiếu dữ liệu, chờ đồng bộ hoặc xung đột; người/nhóm đang chịu trách nhiệm.
- Thời điểm dữ liệu được tổng hợp và phiên bản danh sách kiện.
- COD phải thu đã phát sinh, đã thu và tình trạng bàn giao/đối soát riêng.
- Đường dẫn tra cứu nhật ký, POD và chứng từ có liên quan theo quyền của người dùng.

Với người nhận hoặc người gửi, thông báo nên phản ánh đúng phạm vi, chẳng hạn: “Đã giao 2/3 kiện; 1 kiện đang hoàn theo xác nhận.” Không gửi thông báo “đã giao toàn bộ” từ sự kiện của một kiện.

Khi công bố cập nhật cho hệ thống khác, nên truyền mã vận đơn, phiên bản tổng hợp, thời điểm hiệu lực, các biến đếm và cờ kết thúc. Cần thống nhất hành vi nhận lặp, nhận sai thứ tự và hiệu chỉnh. Nếu bên nhận đã xem phiên bản mới hơn, một thông báo cũ đến sau không được làm lùi kết quả. Chỉ phát lại thông báo “giao đủ” khi có thay đổi nghiệp vụ thật hoặc quy tắc phát lại rõ ràng, không vì thiết bị gửi lại cùng một quét.

## 11. Tiêu chí nghiệm thu theo tình huống

Các kiểm tra dưới đây dùng danh sách kiện đã xác nhận, trừ khi tình huống nói khác. “Không đổi” nghĩa là không đổi kết quả tổng hợp, không có nghĩa bỏ qua việc lưu lịch sử hợp lệ.

| Mã | Dữ kiện/biến cố | Kết quả phải quan sát được |
|---|---|---|
| AC-01 | Ba kiện: `D=1, P=1, T=1` | Giao một phần 1/3; đang xử lý; hiển thị 1 kiện đang hoàn; chưa đóng |
| AC-02 | Ba kiện: `D=1, R=2` | Kết thúc — giao một phần; không ghi giao đủ hoặc hoàn toàn bộ |
| AC-03 | Hai kiện: `R=2` | Kết thúc — không giao được; 0/2 đã giao |
| AC-04 | Ba kiện: `D=3`, mọi bằng chứng hợp lệ | Giao đủ; logistics kết thúc; trạng thái COD vẫn theo dữ liệu tiền |
| AC-05 | Gửi lại cùng sự kiện giao `K1` ba lần | `K1` chỉ được tính một lần; không phát sinh thêm khoản thu hoặc thông báo thay đổi giả |
| AC-06 | Lần giao thứ hai của `K2` đã thành công; bản thất bại lần thứ nhất đến sau | `K2` vẫn ở `D`; lịch sử thể hiện đúng hai lần giao |
| AC-07 | Hai kiện đã giao; kiện thứ ba thuộc danh sách nhưng chưa có sự kiện | Không tính 2/2; giữ phạm vi ba kiện; nêu thiếu dữ liệu và không đóng giao đủ |
| AC-08 | Hai kiện đã giao; kiện còn lại có quyết định hoàn nhưng chưa nhận hoàn | Chưa đóng; kiện còn lại ở `T`, không tự thành `R` |
| AC-09 | Một kiện `E` được thông báo nghi mất, chưa có quyết định đóng | Giữ nghĩa vụ xử lý mở; không dùng quá hạn để tự chuyển thành `X` |
| AC-10 | Danh sách kiện đang thay thế chưa được xác nhận | Chờ đối soát dữ liệu; không công bố mẫu số cuối hoặc đóng vận đơn |
| AC-11 | Một POD chỉ xác định `K1` trong vận đơn ba kiện | Chỉ `K1` có thể được xét sang `D`; hai kiện khác không được suy diễn đã giao |
| AC-12 | Nhận sự kiện giao khi POD bắt buộc chưa đồng bộ | Lưu tình trạng chờ bằng chứng; không chốt `D` trước khi đạt điều kiện |
| AC-13 | Hiệu chỉnh được phê duyệt hủy kết quả giao nhầm của một kiện | Tính lại kiện và vận đơn; có dấu vết trước/sau và lý do; không sửa âm thầm |
| AC-14 | Hai cập nhật kiện gần đồng thời, bản tổng hợp cũ hoàn thành sau | Bản cũ không ghi đè phiên bản mới; không mất kiện đã được xác nhận |
| AC-15 | COD phải thu đã phát sinh 700.000 đồng, thu hợp lệ 650.000 đồng | Báo thiếu thu 50.000 đồng; giữ sự thật giao vật lý; không tự đánh dấu đã đối soát |
| AC-16 | Không còn kiện có hiệu lực nhưng không có bằng chứng hủy hợp lệ | Không chia 0/0, không ghi giao đủ; báo phạm vi không hợp lệ |

Đối với AC-13, thông báo hiệu chỉnh ra bên ngoài cũng phải được kiểm tra nếu kết quả cũ đã công bố. Người điều phối cần biết vận đơn được mở lại vì sửa bằng chứng, không phải vì xuất hiện một lần giao thất bại mới.

## Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân và hệ quả vận hành | Cách sửa cụ thể |
|---|---|---|
| Sự kiện của một kiện ghi đè nhãn toàn vận đơn: “K2 thất bại → vận đơn thất bại” | Nhầm cấp kiện với cấp vận đơn, che mất kiện đã giao và việc còn phải làm | Chuẩn hóa từng kiện rồi tính lại toàn bộ danh sách; `D=1,P=1,T=1` phải là giao một phần, đang xử lý |
| Bỏ kiện chưa có quét khỏi mẫu số: “2 kiện đã giao, không thấy K3 → 2/2” | Dùng nhật ký thay danh sách có hiệu lực, dẫn đến đóng thiếu kiện | Giữ `N=3`, cảnh báo thiếu dữ liệu của K3; chỉ sửa phạm vi bằng nghiệp vụ được duyệt |
| Quét xuất hoàn hoặc quá hạn là coi như đã hoàn | Nhầm quyết định/tiến trình với kết quả có bằng chứng, làm mất trách nhiệm trên tuyến hoàn | Giữ `T` cho đến xác nhận nhận hoàn; quá hạn tạo cảnh báo hoặc `E` theo quy tắc, không tự tạo `R` hay `X` |
| Ba lần gửi cùng POD làm tăng ba kiện giao hoặc ba khoản thu | Đếm bản tin thay vì kiện và khoản thu hợp lệ, gây sai tiền và thông báo | Chống trùng theo nguồn và khóa; cùng khóa khác nội dung phải đối soát, không ghi đè |
| Bản thất bại cũ đến sau làm kiện đã giao quay về đang giao | Chọn theo thời điểm nhận hoặc đồng hồ thiết bị mà không xét lần giao | Liên kết đúng lần thực hiện và chuỗi trách nhiệm; chỉ hiệu chỉnh hiện hành khi có căn cứ và quyền hợp lệ |
| COD phải thu bằng tổng COD nhân tỷ lệ kiện đã giao | Giả định các kiện có giá trị như nhau, dễ báo thiếu thu sai cho kiện hoàn | Dùng phân bổ COD được duyệt và chính sách phát sinh nghĩa vụ; đối chiếu bảng kê để tách lệch thu với lệch bàn giao |
| Có một POD cấp vận đơn là coi toàn bộ kiện đã giao | Không kiểm tra phạm vi ký nhận, đặc biệt khi giao một phần | Xác định rõ mã các kiện được chứng từ bao phủ; thiếu phạm vi thì chờ bổ sung, không nhân bản ảnh cho kiện khác |

## Bài thực hành

Các bài độc lập, tăng dần từ đếm trạng thái đến xử lý dữ liệu và thiết kế hiệu chỉnh. Chỉ dùng hàng hóa thông thường; các kết quả cuối được nêu là hợp lệ trừ khi đề nói đang thiếu bằng chứng.

### Bài 1. Chọn nhãn từ ba nhóm kiện

Vận đơn `VD-101` có danh sách xác nhận gồm `A1, A2, A3`, không hủy hoặc thay thế. `A1` đã giao có POD hợp lệ, `A2` đã có xác nhận nhận hoàn, `A3` giao không thành công lần đầu và được hẹn lại. Chưa xét tiền COD.

Yêu cầu: lập bảng nhóm của ba kiện; tính `N,D,P,T,R,E,X,O`; viết một câu hiển thị cho điều phối. Sau đó xác định kết quả nếu `A3` được nhận hoàn hợp lệ thay vì giao lại.

### Bài 2. Đồng bộ ngoại tuyến và phạm vi POD

`VD-202` có ba kiện `B1,B2,B3` trong danh sách đã xác nhận. `B1` đã giao có POD chỉ rõ `B1`; cùng sự kiện với cùng nội dung được gửi lại hai lần. `B2` có thông báo giao thành công của lần giao thứ hai nhưng POD bắt buộc còn trên thiết bị mất kết nối; trước đó lần giao thứ nhất hẹn lại. `B3` có quyết định hoàn, chưa nhận hoàn. Không có tranh chấp và không xét COD.

Yêu cầu: xác định nhóm hiện hành từng kiện, số kiện được khẳng định đã giao, cờ dữ liệu và điều kiện đóng vận đơn. Nêu cách xử lý khi POD hợp lệ cho `B2` đến rồi bản hẹn lại của lần thứ nhất mới đến sau; kết quả cuối của bài vẫn chưa có xác nhận nhận hoàn `B3`.

### Bài 3. Đối chiếu vận đơn và bảng kê tiền

Vận đơn `VD-517` có bốn kiện `A`, `B`, `C`, `D`. Danh sách đã xác nhận, không hủy hoặc thay kiện. Mọi kết quả cuối nêu dưới đây đều có bằng chứng hợp lệ. COD phân bổ được duyệt là: `A` 250.000 đồng, `B` 150.000 đồng, `C` 400.000 đồng, `D` 200.000 đồng. Chỉ phát sinh phải thu khi kiện tương ứng được giao thành công.

Tại thời điểm tổng hợp:

- `A` đã giao, chứng từ thu 250.000 đồng được chấp nhận. Cùng sự kiện giao được gửi lại hai lần nữa.
- `B` đã giao ở lần giao thứ hai, chứng từ thu 150.000 đồng được chấp nhận. Bản tin thất bại của lần thứ nhất vừa đến muộn.
- `C` đã được điểm đích nhận hoàn xác nhận.
- `D` đang trên tuyến hoàn, chưa xác nhận nhận hoàn.
- Bảng kê đã xác nhận nhận bàn giao 350.000 đồng; số tiền phải bàn giao đến thời điểm đó là toàn bộ khoản đã thu hợp lệ, không có phí hoặc điều chỉnh khác.

Yêu cầu:

- Tính `N,D,T,R,O` và nhãn tổng hợp vận đơn; phân biệt biến đếm `D` với mã kiện `D`.
- Xác định đã được kết thúc logistics chưa và còn thiếu sự kiện nào.
- Tính COD phải thu đã phát sinh, đã thu, lệch thu và lệch bàn giao.
- Xác định nhãn khi kiện có mã `D` được nhận hoàn; giải thích có phải “hoàn toàn bộ” không.

### Bài 4. Thiết kế mở lại sau hiệu chỉnh có thẩm quyền

`VD-404` có danh sách phiên bản 1 gồm `C1,C2,C3`. Bản tổng hợp phiên bản 10 đã công bố `C1=D,C2=D,C3=R`, kết thúc giao một phần. Sau điều tra, quyết định `HC-01` do người có quyền phê duyệt xác nhận quét giao `C2` là nhầm; hủy hiệu lực xác nhận đó và đưa `C2` về chờ giao lại. Không có thay đổi phạm vi và không có xung đột khác. Bản tính cũ dựa trên dữ liệu trước `HC-01` hoàn thành sau quyết định. Chưa có chứng từ điều chỉnh tiền.

Yêu cầu: đặc tả đầu ra phiên bản 11 gồm số đếm, kết quả giao, cờ kết thúc và việc điều phối còn phải làm. Viết bốn tiêu chí Given–When–Then cho áp dụng `HC-01`, gửi lại `HC-01`, bản tính cũ đến sau và thông báo hiệu chỉnh cho nơi đã nhận phiên bản 10. Nêu dấu vết bắt buộc và nguyên tắc xử lý tiền, không tự giả định số tiền hoặc nghiệp vụ hoàn tiền.

<details>
<summary>Đáp án gợi ý cho 4 bài thực hành</summary>

1. **Bài 1:** `A1=D,A2=R,A3=P`; `N=3,D=1,P=1,R=1,T=E=X=0,O=1`. Hiển thị “Đã giao 1/3 kiện; 1 kiện đã hoàn, 1 kiện chờ giao lại; đang xử lý”. Lần giao thất bại chưa kết thúc `A3`. Nếu `A3` nhận hoàn thì `D=1,R=2,O=0`, nhãn “kết thúc — giao một phần”; không gọi hoàn toàn bộ vì `A1` thực sự đã giao.
2. **Bài 2:** `B1=D,B2=P,B3=T`, nên `N=3,D=1,P=1,T=1,O=2`. Giữ `B2` ở nhóm chưa có kết quả cuối, kèm “chờ POD/đồng bộ”; một POD chỉ bao phủ `B1` không chứng minh đã nhận `B2`. Hai bản gửi lặp không tăng số đếm. Chưa được đóng; nếu biết dữ liệu bắt buộc còn ngoại tuyến thì cờ chờ đồng bộ phải thể hiện rõ. Khi POD `B2` hợp lệ đến, `D=2,T=1,O=1`; bản hẹn lại của lần thứ nhất chỉ bổ sung lịch sử và không hạ `B2`. Vận đơn vẫn giao một phần, đang xử lý vì `B3` chưa nhận hoàn.
3. **Bài 3:** `N=4,D=2,T=1,R=1,P=E=X=0,O=1`; nhãn “giao một phần 2/4, đang xử lý”, có một kiện đang hoàn. Chữ `D` trong công thức là số kiện đã giao, khác kiện mang mã `D`. Chưa kết thúc vì còn cần xác nhận nhận hoàn hợp lệ cho kiện này hoặc quyết định xử lý cuối đúng quy trình nếu phát sinh ngoại lệ. COD phải thu và đã thu đều `250.000 + 150.000 = 400.000 đồng`, lệch thu 0; phải bàn giao 400.000 đồng, đã nhận 350.000 đồng nên lệch bàn giao `-50.000 đồng`. Hai bản gửi lặp không tạo khoản thu mới; 600.000 đồng phân bổ cho hai kiện không giao không phải thiếu thu theo chính sách đề. Khi kiện `D` nhận hoàn, cơ cấu thành `D=2,R=2,O=0`, nhãn “kết thúc — giao một phần”, không phải hoàn toàn bộ. Khoản lệch bàn giao vẫn cần xử lý riêng.
4. **Bài 4:** Phiên bản 11 phải là `C1=D,C2=P,C3=R`; `N=3,D=1,P=1,R=1,T=E=X=0,O=1`, giao một phần 1/3, logistics mở lại để điều phối giao `C2`. Đây là giảm số kiện đã giao có căn cứ, không phải lỗi cho phép bỏ qua hiệu chỉnh.
    - **Given** phiên bản 10 và `HC-01` hợp lệ, **When** áp dụng quyết định, **Then** vô hiệu kết quả giao nhầm, công bố phiên bản 11 với các giá trị trên và công việc giao lại `C2`.
    - **Given** `HC-01` đã áp dụng, **When** nhận lại cùng quyết định cùng nội dung, **Then** không hủy thêm kết quả khác, không tạo lần giao hay thông báo thay đổi giả.
    - **Given** phiên bản 11 đã hiệu lực, **When** bản tính dựa trên dữ liệu trước `HC-01` hoàn thành, **Then** không được ghi đè phiên bản 11 hoặc đóng lại vận đơn.
    - **Given** nơi tích hợp đã nhận phiên bản 10, **When** công bố hiệu chỉnh, **Then** gửi mã vận đơn, phiên bản 11, tham chiếu quyết định và kết quả sửa; bên nhận không áp dụng lại phiên bản 10 nếu nó tới sau.
    - Dấu vết gồm sự kiện/POD gốc, quyết định và người phê duyệt, lý do, thời điểm hiệu lực, trạng thái trước/sau, phiên bản danh sách và bản tổng hợp. Tiền đã thu vẫn là sự kiện tiền cần tra chứng từ; mở đối soát liên quan, không tự xóa khoản thu hoặc hoàn tiền khi chưa có căn cứ.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao vận đơn kết thúc giao một phần không đồng nghĩa đơn hàng đã hoàn tất?
2. Điều gì khác nhau giữa `T` và `R`, và vì sao khác biệt đó ảnh hưởng điều kiện đóng vận đơn?
3. Vì sao số kiện đã giao không phải đại lượng chỉ được phép tăng trong mọi tình huống?
4. Khi một POD chỉ ghi mã vận đơn có ba kiện nhưng không xác định phạm vi nhận, có được chuyển cả ba sang `D` không? Vì sao?
5. Một vận đơn không còn kiện có hiệu lực có tự động thỏa “mọi kiện đã giao” không?
6. Thu đủ từ người nhận nhưng bảng kê nộp thiếu là lệch thu hay lệch bàn giao? Vì sao không thay kết quả giao để bù chênh lệch?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. Vận đơn chỉ bao phủ một phạm vi vận chuyển; đơn hàng có thể còn vận đơn khác và nghĩa vụ chưa xong. Kết thúc giao một phần còn cho biết có kiện không giao được, không phải xác nhận hoàn tất mọi yêu cầu của đơn.
2. `T` là đang hoàn và còn nghĩa vụ bàn giao trên tuyến hoàn; `R` đã có xác nhận nhận hoàn hợp lệ. Chuyển `T` sang `R` có thể làm số kiện mở về 0 dù số kiện đã giao không tăng.
3. Một xác nhận giao có thể bị hủy hiệu lực bằng quyết định có thẩm quyền khi phát hiện nhầm kiện hoặc bằng chứng không hợp lệ. Phải tính lại và lưu dấu vết, không dùng quy tắc chỉ tăng để giữ một kết quả sai.
4. Không được tự suy diễn. Cần xác định chứng từ có thực sự bao phủ ba kiện theo quy tắc ký nhận hay không; khi giao một phần, phải chỉ ra kiện thực nhận để không gán bằng chứng của kiện này cho kiện khác.
5. Không. Nếu toàn bộ được hủy hợp lệ trước nhận hàng thì hiển thị hủy với lịch sử chứng minh; nếu không thì phạm vi đang không hợp lệ/chưa đủ. Không dùng tỷ lệ `0/0` hoặc coi tập rỗng là giao đủ.
6. Là lệch bàn giao khi khoản thu hợp lệ đã đủ nhưng tiền nhận theo bảng kê thiếu. Sự thật giao hàng và chuỗi trách nhiệm tiền là hai chiều khác nhau; sửa số kiện giao sẽ che sai phạm tiền chứ không giải quyết nó.

</details>

## Checklist nghiệm thu

- [ ] Danh sách kiện có hiệu lực có phiên bản, xác nhận phạm vi và dấu vết hủy/chia/thay thế; kiện gốc và kiện con không bị đếm đôi.
- [ ] Mỗi kiện được xếp đúng một nhóm, kiểm tra được `N=P+D+T+R+E+X` và `N=O+F`.
- [ ] Bảng quyết định phân biệt giao đủ, giao một phần đang xử lý, kết thúc giao một phần và kết thúc không giao được.
- [ ] Không đóng khi còn `P,T,E`; điều kiện chuyển `D,R,X` truy được về bằng chứng và thẩm quyền tương ứng.
- [ ] Kiện chưa có quét vẫn ở phạm vi; khi danh sách hoặc bằng chứng mâu thuẫn, đầu ra nêu chờ đối soát và không chốt kết luận cuối.
- [ ] POD ghi rõ kiện được bao phủ; kiểm thử chứng từ nhiều kiện và chứng từ chỉ bao phủ một phần.
- [ ] Gửi lại cùng sự kiện không tăng số kiện, khoản thu hoặc thông báo; cùng mã khác nội dung tạo xung đột để xử lý.
- [ ] Nhật ký thất bại đến muộn không hạ kết quả giao hợp lệ của lần sau; thiếu dữ liệu khi mất kết nối không bị coi là giao thất bại.
- [ ] Hiệu chỉnh có phê duyệt lưu được trước/sau và căn cứ; bản tổng hợp cũ không ghi đè bản mới, nơi đã nhận kết quả cũ có thông tin sửa tương ứng.
- [ ] COD theo phân bổ và chính sách được duyệt; tính lệch thu riêng với lệch bàn giao bằng chứng từ, không nhân tổng COD với tỷ lệ kiện.
- [ ] Trường hợp `N=0` có nhánh hủy hợp lệ hoặc phạm vi không hợp lệ; không có phép chia `0/0` hay nhãn giao đủ cho tập rỗng.
- [ ] Màn hình/tích hợp nêu phiên bản, thời điểm tổng hợp, cơ cấu kiện và việc còn phải làm; quyền tra POD, nhật ký và chứng từ tiền được giới hạn theo vai trò.

## Kết luận

Trạng thái vận đơn là kết quả tổng hợp từ các kiện có hiệu lực và bằng chứng đã được chấp nhận. Một lần giao thất bại không kết thúc kiện; một kiện đã giao không kết thúc cả vận đơn; một quyết định hoàn chưa phải xác nhận đã hoàn. Để kết luận đúng khi giao một phần, BA cần giữ riêng ba câu trả lời: **đã giao được bao nhiêu, còn kiện nào phải xử lý, tiền thu hộ đã đối soát đến đâu**.

## Tài liệu tham khảo

Các tài liệu dưới đây hỗ trợ định nghĩa sự kiện, từ vựng và định danh đơn vị logistics. Sáu nhóm kiện và bảng quyết định trong bài là mô hình đặc tả minh họa; không phải bộ trạng thái bắt buộc do GS1 quy định, cũng không thay thế chính sách COD và chứng từ bàn giao của doanh nghiệp.

1. [GS1 — EPCIS (Electronic Product Code Information Services)](https://www.gs1.org/standards/epcis). Tra mô hình sự kiện truy xuất, đối tượng liên quan, thời điểm sự kiện và khai báo hiệu chỉnh để đặc tả căn cứ tổng hợp, thay vì dùng bản tin đến sau làm sự thật duy nhất.
2. [GS1 — Core Business Vocabulary (CBV)](https://www.gs1.org/standards/cbv). Tra từ vựng chuẩn về bước nghiệp vụ và tình trạng đối tượng, làm cơ sở lập bảng ánh xạ mã quét từ đối tác sang nhóm kiện đã được doanh nghiệp duyệt.
3. [GS1 — GS1 Logistic Label Guideline, trong danh mục tiêu chuẩn chính thức](https://www.gs1.org/standards). Tra hướng dẫn nhãn logistics và mã SSCC để phân biệt định danh đơn vị logistics với mã đơn hàng/vận đơn; hỗ trợ kiểm soát phạm vi kiện qua bàn giao và chia hoặc thay kiện.
