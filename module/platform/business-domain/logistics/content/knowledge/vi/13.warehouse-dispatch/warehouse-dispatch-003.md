# Đối chiếu đơn đã đóng gói với số kiện có mặt tại cửa xuất

> **Trọng tâm bài học:** Đối chiếu từng mã kiện đã đóng gói với bằng chứng hiện diện ở đúng cửa xuất, đúng chuyến và đúng phiên bản kế hoạch, thay vì chỉ so hai tổng số. **Nguyên tắc cốt lõi:** Chỉ cho phép bàn giao những kiện đã xác minh đủ điều kiện; quét trùng, kiện bị giữ hoặc sự kiện đến muộn không được làm tăng số kiện thực nhận hay xóa nghĩa vụ của phần còn lại.

## Mục tiêu học tập

- Phân biệt đơn hàng, kiện hàng, vận đơn và lần giao để chọn đúng đơn vị đối chiếu tại cửa xuất.
- Tính các tập kiện kỳ vọng, hiện diện, thiếu, ngoài danh sách và bị giữ từ danh sách có phiên bản và nhật ký quét.
- Xác định tập được phép xuất sau khi áp dụng điều kiện đủ nhóm, lệnh giữ và quyền duyệt xuất một phần.
- Thiết kế phiếu đối chiếu truy được danh tính kiện, bằng chứng và trách nhiệm trước và sau bàn giao.
- Viết tiêu chí nghiệm thu cho quét trùng, sự kiện sai thứ tự, mất kết nối và chênh lệch thực nhận, không nhầm với kết quả giao hoặc thu COD.

## Bối cảnh và phạm vi đối chiếu

Một đơn hàng có thể đã hoàn tất đóng gói nhưng các kiện của đơn vẫn nằm ở nhiều vị trí: cuối dây chuyền đóng gói, khu kiểm tra lại, làn chờ khác hoặc cửa xuất. Ngược lại, cửa xuất có thể đang giữ một kiện thuộc chuyến khác. Vì vậy, câu hỏi “đã đóng gói bao nhiêu đơn?” không trả lời được câu hỏi “có thể bàn giao những kiện nào cho chuyến này?”.

Trong phạm vi chương **Xuất kho**, bài học xem cửa xuất là điểm kiểm soát giữa hoàn tất chuẩn bị hàng và bàn giao vận chuyển. Người phân tích nghiệp vụ cần mô tả được:

- Những kiện nào được chờ đợi tại đúng cửa xuất cho đúng đợt bàn giao.
- Bằng chứng nào đủ để xác nhận kiện thực sự đang có mặt, thay vì chỉ có một lần gửi dữ liệu quét.
- Cách nhận diện thiếu kiện, thừa kiện, sai làn, kiện đang bị giữ và sai phiên bản đóng gói.
- Khi nào được xuất một phần, ai có quyền chấp thuận và phần còn lại tiếp tục do ai chịu trách nhiệm.
- Tiêu chí nghiệm thu khi quét trùng, mất kết nối hoặc sự kiện đến không theo thứ tự.

Toàn bộ mã đơn, số tiền, thời hạn và chính sách trong các tình huống dưới đây là **dữ liệu giả định để học phân tích nghiệp vụ logistics**, không phải quy định chung của mọi kho. Hệ thống cụ thể phải cấu hình hoặc thỏa thuận chính sách tương ứng trước khi áp dụng.

## 1. Chọn đúng đối tượng đếm

### 1.1. Bốn đối tượng không được gộp thành một

| Đối tượng | Câu hỏi nghiệp vụ nó trả lời | Ví dụ trong bài |
|---|---|---|
| Đơn hàng | Khách đã yêu cầu những mặt hàng, số lượng và điều kiện thực hiện nào? | `DH-301` gồm nhiều dòng hàng |
| Kiện hàng | Đơn vị vật lý nào đang được di chuyển, quét và bàn giao? | `K-01`, `K-02` là hai kiện của `DH-301` |
| Vận đơn | Đơn vị theo dõi vận chuyển nào gắn với những kiện nào? | `VD-301` theo dõi hai kiện `K-01`, `K-02` |
| Lần giao | Một nỗ lực giao tại đầu nhận đã diễn ra thế nào? | Lần giao thứ nhất của `VD-301` sau khi hàng rời kho |

Nếu áp dụng định danh chuẩn GS1, SSCC dùng để nhận diện từng đơn vị logistics và liên kết hàng vật lý với thông tin vận chuyển. Các mã ngắn như `K-01` trong bài chỉ là mã minh họa nội bộ, không phải cấu trúc SSCC; tra cứu [GS1 Việt Nam: SSCC](https://gs1.gov.vn/vi/standards/identify/sscc) khi thiết kế quy tắc cấp mã chuẩn.

Trong ví dụ, một đơn gắn với một vận đơn cho dễ đọc. Đây **không phải** ràng buộc chung: thực tế thiết kế có thể cho một đơn tách thành nhiều vận đơn hoặc một vận đơn chứa nhiều kiện. Quy tắc đối chiếu phải dùng quan hệ đã xác nhận trong dữ liệu của đơn vị, không suy ra từ độ giống nhau của mã.

“Đã đóng gói” là kết quả của công đoạn chuẩn bị. “Có mặt tại cửa xuất” là tình trạng vị trí vật lý đã được xác minh. “Đã bàn giao vận chuyển” là kết quả chuyển trách nhiệm theo bằng chứng bàn giao. “Đã giao thành công” thuộc quá trình giao nhận sau đó. Không được dùng một cờ hoàn thành duy nhất thay cho cả bốn ý nghĩa.

### 1.2. Đếm kiện riêng biệt, không đếm lượt quét

Ba bản tin có cùng mã kiện không làm phát sinh ba kiện. Ngược lại, hai kiện thuộc một vận đơn không thể chỉ được đối chiếu bằng một lần quét mã vận đơn nếu quy trình chưa chứng minh được cả hai kiện đều hiện diện.

Một báo cáo nên đặt các chỉ số cạnh nhau nhưng giữ riêng đơn vị:

- Số đơn thuộc đợt xuất.
- Số vận đơn thuộc đợt xuất.
- Số kiện dự kiến, số kiện xác minh có mặt, số kiện được phép bàn giao.
- Số kiện thiếu, ngoài danh sách, bị giữ hoặc chưa rõ danh tính.

Không cộng “3 đơn + 5 kiện” thành một tổng. Cũng không dùng tỷ lệ đơn đóng gói xong để thay thế tỷ lệ kiện đã tập kết đủ tại cửa.

## 2. Chốt một danh sách kỳ vọng có phiên bản

### 2.1. Không lấy toàn bộ đơn đóng gói xong làm danh sách cửa xuất

Giả sử kho có hai chuyến đi hai tuyến khác nhau. Một đơn đã đóng gói cho tuyến Đông không đương nhiên là hàng thiếu của cửa xuất tuyến Tây. Danh sách kỳ vọng cần được tạo từ **kế hoạch xuất đã được xác nhận**, rồi liên kết về kết quả đóng gói.

Một dòng kỳ vọng tối thiểu nên xác định:

| Dữ liệu | Ý nghĩa đối với kiểm soát tại cửa |
|---|---|
| Mã đợt xuất và phiên bản danh sách | Biết đang đối chiếu với phương án nào |
| Mã chuyến hoặc lượt lấy hàng, đối tác nhận | Ngăn giao nhầm người hoặc nhầm lượt nhận |
| Cửa xuất, làn chờ được chỉ định | Giới hạn địa điểm phải xác minh |
| Mã kiện ổn định | Đơn vị đối chiếu vật lý |
| Mã đơn, mã vận đơn liên quan | Truy vết mức hoàn tất của từng đối tượng |
| Phiên bản đóng gói, số kiện của nhóm | Phát hiện kiện cũ sau đóng gói lại hoặc tách/gộp |
| Trạng thái kiểm tra, cờ giữ và lý do | Kiện có mặt nhưng có được đi hay không |
| Người lập, người duyệt, mốc hiệu lực | Giải thích thay đổi và trách nhiệm |

Cần đọc được danh tính từng kiện, không chỉ đọc một con số “tổng 20 kiện”. Hai danh sách đều có 20 kiện vẫn có thể khác nhau một kiện và gây giao nhầm.

### 2.2. Thay đổi phải để lại dấu vết

Sau khi danh sách `v7` đã được dùng để đối chiếu, một kiện được chuyển sang chuyến sau phải có quyết định điều chỉnh và phiên bản kế hoạch mới. Không xóa kiện thiếu khỏi danh sách chỉ để bảng cân bằng về số lượng.

Nên lưu được:

1. Danh sách cũ kỳ vọng gì.
2. Ai yêu cầu bỏ, thêm hoặc chuyển kiện.
3. Lý do, thời điểm hiệu lực và người có quyền duyệt.
4. Danh sách mới khác gì.
5. Phiếu đối chiếu, bản bàn giao nào đã tham chiếu phiên bản cũ và cần hủy hoặc lập lại.

Thay đổi kế hoạch hợp lệ có thể làm hết một chênh lệch ở phiên bản mới, nhưng không làm biến mất lịch sử thiếu kiện ở lần kiểm trước đó.

## 3. Mô hình đối chiếu theo tập hợp

Xét một đợt xuất, một cửa và một thời điểm chốt cụ thể:

- `E`: tập mã kiện **kỳ vọng** theo phiên bản kế hoạch đang có hiệu lực.
- `O`: tập mã kiện đã được **xác minh hiện diện** ở đúng cửa tại thời điểm chốt.
- `H`: tập mã kiện đang có lý do giữ còn hiệu lực, chẳng hạn sai nhãn, rách bao bì hoặc chờ xác nhận thay đổi đóng gói.
- `L = (E ∩ O) \ H`: tập kiện khớp danh sách, có mặt và chưa bị giữ. Đây mới là **ứng viên được xuất**, chưa phải bằng chứng đã bàn giao.

Các chênh lệch chính:

```text
Thiếu tại cửa       = E \ O
Ngoài danh sách     = O \ E
Có mặt nhưng bị giữ = E ∩ O ∩ H
Ứng viên được xuất  = (E ∩ O) \ H
```

`H` được theo dõi riêng với vị trí. Một kiện có thể vừa thuộc danh sách giữ vừa chưa có mặt tại cửa. Khi đó nó vẫn thuộc nhóm “thiếu tại cửa”; lý do giữ là thông tin bổ sung. Không cộng máy móc mọi cột lý do thành tổng kiện vì các nhãn nguyên nhân có thể chồng lấp.

### 3.1. Cân bằng số lượng không đủ

Nếu `E = {K-01, K-02, K-03}` và `O = {K-01, K-02, K-09}` thì cả hai bên cùng có ba kiện. Kết quả đúng vẫn là:

- Thiếu `K-03`.
- Có `K-09` ngoài danh sách.
- Chỉ `K-01`, `K-02` có khả năng tiếp tục, tùy điều kiện của nhóm xuất.

Điều kiện `|E| = |O|` chỉ là một kiểm tra sơ bộ. Muốn xác nhận danh tính khớp phải có `E = O`, đồng thời giải quyết các cờ giữ và các điều kiện cho phép xuất. “Khớp danh tính” cũng không tự động chứng minh đúng hàng bên trong; kết quả kiểm tra đóng gói và niêm phong là bằng chứng liên quan cần được bảo toàn.

### 3.2. Không đưa mọi bản tin quét vào `O`

`O` không phải danh sách tất cả mã từng được quét trong ngày. Để một bản ghi được dùng làm bằng chứng hiện diện, cần kiểm tra theo quy trình đã thỏa thuận, chẳng hạn:

- Mã đã được nhận diện duy nhất và ánh xạ về đúng kiện ổn định.
- Thiết bị hoặc người xác nhận đang thao tác tại đúng cửa/làn.
- Sự kiện không bị hủy và chưa có bằng chứng hợp lệ cho thấy kiện đã rời vị trí đó.
- Không có xung đột vị trí chưa xử lý.
- Mốc kiểm tra vẫn phù hợp với thời điểm chốt; nếu kiện có thể bị di chuyển sau quét thì phải có kiểm soát ra khỏi làn hoặc tái kiểm tra.

Nếu không thể xác minh, ghi “chưa đủ bằng chứng hiện diện”, không tự suy đoán “có mặt” và cũng không mặc định là mất hàng. Quy tắc phải nói rõ cần kiểm lại ở đâu, bởi ai.

## 4. Tổ chức thao tác tại cửa xuất

```mermaid
flowchart TD
    A["Chốt danh sách kỳ vọng có phiên bản"] --> B["Quét và xác minh kiện tại đúng cửa"]
    B --> C["Chuẩn hóa mã và loại trùng sự kiện"]
    C --> D["So danh tính từng kiện và cờ giữ"]
    D --> E{"Còn chênh lệch hoặc chưa đủ điều kiện?"}
    E -->|Có| F["Lập ngoại lệ và giao người xử lý"]
    F --> G["Kiểm lại bằng chứng hoặc duyệt thay đổi kế hoạch"]
    G --> B
    E -->|Không| H["Chốt danh sách được phép bàn giao"]
    H --> I["Kiểm soát chuyển hàng lên phương tiện"]
    I --> J["Xác nhận số kiện bên nhận thực nhận"]
    J --> K["Lưu bằng chứng bàn giao và phần chưa chuyển trách nhiệm"]
```

Sơ đồ không có nghĩa mọi sai lệch đều phải dừng toàn bộ cửa xuất. Phạm vi dừng có thể là một kiện, một vận đơn, một nhóm hàng hoặc cả chuyến, tùy chính sách đã duyệt. Yêu cầu nghiệp vụ phải xác định phạm vi đó, tránh việc một lỗi nhỏ làm tắc toàn bộ kho hoặc một lỗi quan trọng bị bỏ qua.

### 4.1. Tách ba lần kiểm soát

| Điểm kiểm soát | Điều được xác nhận | Chưa được kết luận |
|---|---|---|
| Tập kết tại cửa | Những kiện nào đang hiện diện trong vùng kiểm soát | Chưa chắc đã lên xe |
| Chuyển lên phương tiện | Những kiện nào đã được đưa qua điểm kiểm soát lên đúng phương tiện | Chưa chắc bên vận chuyển chấp nhận đủ |
| Bên nhận xác nhận | Những kiện nào được chấp nhận theo chứng từ/bằng chứng bàn giao | Chưa phải giao thành công cho người nhận cuối |

Nếu sáu kiện khớp tại cửa nhưng chỉ năm kiện lên xe, biên bản không được tự ghi sáu kiện đã bàn giao. Nếu xe nhận năm kiện trong khi một kiện vẫn nằm ở làn, trách nhiệm của kiện còn lại tiếp tục thuộc công đoạn đang giữ nó theo thỏa thuận, không được chuyển chỉ vì đã bấm “hoàn tất chuyến”.

### 4.2. Trách nhiệm và bằng chứng xử lý ngoại lệ

| Ngoại lệ | Hành động cần làm rõ | Bằng chứng khép ngoại lệ |
|---|---|---|
| Thiếu kiện | Tìm theo vị trí cuối, xác minh ở bàn đóng gói hoặc làn khác | Kiểm tra lại có người thực hiện và vị trí xác định; quét xác nhận khi đưa đúng cửa |
| Kiện ngoài danh sách | Cách ly khỏi lượt xuất đang kiểm, xác định đợt đúng | Ghi nhận rời làn sai và tiếp nhận tại làn đúng hoặc quyết định bổ sung hợp lệ |
| Sai nhãn | Giữ kiện, xác minh danh tính trước khi in lại | Mối liên hệ nhãn cũ/mới, người duyệt, kết quả kiểm lại |
| Mở kiện đóng gói lại | Vô hiệu hóa cấu hình kiện cũ theo quy trình | Phiên bản đóng gói mới và danh sách kiện thay thế đã được xác nhận |
| Hỏng bao bì | Giữ hoặc chuyển công đoạn xử lý phù hợp | Kết quả xử lý, kiểm lại và người có quyền gỡ giữ |
| Chưa xác định danh tính | Không đưa vào tập kiện được xuất | Biên bản nhận diện được duyệt; không gán đại vào mã đang thiếu |

Một ghi chú “đã xử lý” không đủ. Phải biết vấn đề đã được xử lý bằng việc di chuyển hàng thật, sửa một nhận dạng sai hay thay đổi kế hoạch xuất.

## 5. Sản phẩm mẫu: đối chiếu sáu kiện dự kiến với sáu kiện nhìn thấy

### 5.1. Kế hoạch và chính sách giả định

Đợt `DX-17`, cửa `CX-02`, chuyến `CH-08`, danh sách `v7` có sáu kiện. Tất cả đã đóng gói xong. Trong tình huống này, một vận đơn có nhiều kiện chỉ được xuất khi đủ cả nhóm; xuất thiếu cần người điều phối có quyền phê duyệt riêng trước khi bàn giao. Các vận đơn độc lập đã đủ điều kiện được chốt riêng, không bắt buộc chờ toàn bộ đợt.

| Đơn | Vận đơn | Kiện kỳ vọng | Ghi chú |
|---|---|---|---|
| `DH-301` | `VD-301` | `K-01`, `K-02` | Hai kiện cùng nhóm |
| `DH-302` | `VD-302` | `K-03` | Một kiện |
| `DH-303` | `VD-303` | `K-04`, `K-05` | Hai kiện cùng nhóm |
| `DH-304` | `VD-304` | `K-06` | Một kiện |

Tại lần kiểm thứ nhất, nhân viên ghi nhận:

| Kiện | Kết quả xác minh | Cờ giữ hoặc vấn đề |
|---|---|---|
| `K-01` | Có mặt đúng `CX-02` | Không |
| `K-02` | Có mặt đúng `CX-02` | Có hai lượt quét, trong đó một lượt dùng nhãn cũ đã có ánh xạ hợp lệ |
| `K-03` | Có mặt đúng `CX-02` | Không |
| `K-04` | Đang ở bàn đóng gói, chưa được chuyển ra cửa | Chưa có mặt |
| `K-05` | Có mặt đúng `CX-02` | Nhóm `VD-303` chưa đủ |
| `K-06` | Có mặt đúng `CX-02` | Đang giữ vì nhãn gắn sai thông tin tuyến |
| `K-09` | Có mặt tại `CX-02` nhưng thuộc chuyến khác | Ngoài danh sách `v7` |

`K-09` là một kiện thật, không phải một mã quét lỗi. Vì vậy tại cửa đúng là có sáu kiện vật lý, nhưng không phải sáu kiện cần cho chuyến này.

### 5.2. Tính kết quả trước khi xử lý

```text
E = {K-01, K-02, K-03, K-04, K-05, K-06}          → 6 kiện
O = {K-01, K-02, K-03, K-05, K-06, K-09}          → 6 kiện
H = {K-06}

Thiếu:          {K-04}                            → 1 kiện
Ngoài danh sách:{K-09}                            → 1 kiện
Có mặt bị giữ:  {K-06}                            → 1 kiện
L:              {K-01, K-02, K-03, K-05}          → 4 ứng viên
```

Hai lượt quét `K-02` không làm `O` tăng lên bảy. Trong bốn ứng viên, `K-05` chưa được phép đi riêng vì thiếu `K-04` và chưa có phê duyệt xuất một phần. Nếu chính sách cho phép chốt các nhóm độc lập, tập được phép bàn giao lúc này chỉ gồm `K-01`, `K-02`, `K-03`: **ba kiện của hai vận đơn đầy đủ**. Đây vẫn chưa phải số kiện đã bàn giao.

Có thể trình bày tình trạng theo nhóm:

| Vận đơn | Đóng gói | Hiện diện đúng cửa | Đủ điều kiện tại lần kiểm đầu |
|---|---|---|---|
| `VD-301` | 2/2 kiện | 2/2 | Có |
| `VD-302` | 1/1 kiện | 1/1 | Có |
| `VD-303` | 2/2 kiện | 1/2 | Không, chờ kiện còn thiếu hoặc duyệt tách |
| `VD-304` | 1/1 kiện | 1/1 | Không, còn lệnh giữ |

### 5.3. Khép ngoại lệ và kiểm lại

Trên nhánh xử lý chính, kho thực hiện ba việc:

1. Đưa `K-04` từ bàn đóng gói tới `CX-02`, ghi nhận vị trí đi/đến và kiểm lại.
2. Đưa `K-09` ra khỏi làn đang kiểm soát, chuyển về khu chờ đúng chuyến. Không xóa bản ghi nó từng ở cửa sai.
3. Xác minh `K-06`, thay nhãn theo quyết định có thẩm quyền, lưu liên hệ nhãn cũ/mới, kiểm lại rồi mới gỡ lệnh giữ.

Nếu không có thay đổi kế hoạch, `E` vẫn theo `v7`. Sau lần kiểm thứ hai:

```text
O = E = {K-01, K-02, K-03, K-04, K-05, K-06}
H = tập rỗng
Thiếu = 0; ngoài danh sách = 0; có mặt bị giữ = 0.
```

Sáu kiện đủ điều kiện tại cửa. Nếu cả sáu tiếp tục được xác nhận lên đúng phương tiện và bên nhận chấp nhận đủ theo bằng chứng đã thỏa thuận, mới ghi nhận sáu kiện đã bàn giao. Nếu bên nhận từ chối `K-06`, kết quả bàn giao thực tế là năm kiện nhận và một kiện chưa chuyển trách nhiệm; đồng thời phải xử lý lại tính đầy đủ của nhóm liên quan theo chính sách.

### 5.4. Phiếu đầu ra và các quyết định thiết kế

Phiếu mẫu `DC-DX17-02` tham chiếu `DX-17/v7`, `CX-02`, `CH-08`, ghi người kiểm là **nhân viên cửa xuất**, người xác nhận thay nhãn/gỡ giữ là **giám sát có thẩm quyền** và bên nhận là **đại diện vận chuyển của chuyến**. Trong triển khai thật phải lưu định danh cá nhân và mã bằng chứng tương ứng, không chỉ tên vai trò. Phiếu lưu từng lần kiểm, không ghi đè lần trước:

| Lần ghi nhận | Kỳ vọng | Hiện diện đúng cửa | Ứng viên chưa bị giữ | Được phép bàn giao | Đã được bên nhận chấp nhận |
|---|---|---|---|---|---|
| Kiểm 1, trước xử lý | `K-01…K-06` | `K-01,K-02,K-03,K-05,K-06,K-09` | `K-01,K-02,K-03,K-05` | `K-01,K-02,K-03` | Chưa có bằng chứng nhận |
| Kiểm 2, sau ba việc ở 5.3 | `K-01…K-06` | `K-01…K-06` | `K-01…K-06` | `K-01…K-06` | Chưa có bằng chứng nhận |
| Khép nhánh chính sau xác nhận lên xe và nhận đủ | `K-01…K-06` | Dùng ảnh chụp kiểm 2, không coi là vị trí hiện tại sau khi xe đi | Đã chốt tại kiểm 2 | Đã chốt tại kiểm 2 | `K-01…K-06`, tổng 6 kiện; tham chiếu biên bản có bên giao/nhận |

Ký hiệu `K-01…K-06` ở bảng là cách viết gọn sáu mã từ `K-01` đến `K-06`; dữ liệu tác nghiệp phải lưu đầy đủ sáu danh tính. Ba ngoại lệ của lần kiểm 1 được khép bằng bằng chứng đưa `K-04` tới đúng cửa, chuyển `K-09` về đúng khu chờ và kiểm lại/gỡ giữ `K-06`. Nhật ký của hai lượt quét `K-02` vẫn tồn tại nhưng chỉ đóng góp một kiện.

Bộ quyết định sau đi kèm phiếu, áp dụng từ trên xuống cho từng kiện; các lý do chặn khác vẫn được lưu để không mất thông tin:

| Ưu tiên | Điều kiện | Kết quả trên phiếu | Việc cần có trước lần kiểm tiếp |
|---|---|---|---|
| 1 | Chưa rõ danh tính hoặc xung đột vị trí chưa giải quyết | Chưa đủ bằng chứng, không cho xuất | Xác minh danh tính/vị trí và người chịu trách nhiệm |
| 2 | Có mặt nhưng không thuộc danh sách hiệu lực | Ngoài danh sách, không cho xuất theo đợt này | Chuyển đúng làn hoặc duyệt bổ sung có phiên bản |
| 3 | Thuộc danh sách nhưng chưa xác minh ở cửa | Thiếu tại cửa, không cho xuất | Tìm và xác minh hiện diện hoặc đổi kế hoạch hợp lệ |
| 4 | Khớp danh tính/vị trí nhưng còn lệnh giữ | Có mặt bị giữ, không cho xuất | Xử lý lý do giữ, kiểm lại và gỡ giữ đúng quyền |
| 5 | Không bị giữ nhưng thiếu thành viên của nhóm bắt buộc đủ và chưa có phê duyệt xuất tách hợp lệ | Chờ đủ nhóm, chưa cho xuất riêng | Bổ sung thành viên hoặc có phê duyệt xuất tách cụ thể |
| 6 | Khớp, không bị giữ và đủ nhóm hoặc được duyệt tách | Cho phép bàn giao, chưa ghi đã nhận | Kiểm soát lên xe và thu bằng chứng bên nhận chấp nhận |

**Ba lựa chọn thiết kế và lý do:**

1. **Giữ ảnh chụp có phiên bản:** Phiếu kiểm 1 vẫn chỉ ra từng chênh lệch dù kiểm 2 đã đủ, giúp truy nguyên việc tìm kiện và thay nhãn; không sửa lịch sử thành “đủ từ đầu”.
2. **Tách ứng viên, quyền xuất và thực nhận:** `K-05` đạt điều kiện cá thể nhưng chưa đạt điều kiện nhóm; chỉ sau kiểm soát tiếp theo mới có kết quả bàn giao. Ba cột tách biệt ngăn số tại cửa bị dùng sai làm số thực nhận.
3. **Khép theo bằng chứng và người chịu trách nhiệm:** Chuyển làn, nhận diện lại và gỡ giữ là ba hành động khác nhau. Lưu đúng bằng chứng cho từng hành động giúp giám sát biết ai còn phải xử lý, không cho một nút “bỏ qua lỗi” che mọi ngoại lệ.

**Nhánh biên không cộng dồn:** Nếu bên nhận từ chối `K-06` sau kiểm 2, giữ nguyên kết quả kiểm 2 nhưng phiếu bàn giao ghi năm mã được nhận và `K-06` chưa nhận kèm lý do, vị trí giữ thực tế và người tiếp tục xử lý. Không đánh dấu cả đợt hoàn tất; đánh giá lại kế hoạch của `VD-304`. Đây là thay đổi kết quả chuyển trách nhiệm, không phải bằng chứng rằng lần kiểm cửa trước đó đã đếm sai.

## 6. Xuất một phần: chấp thuận rõ, không làm mất phần thiếu

Xét **nhánh thay thế**, không cộng dồn với nhánh xử lý ở trên: `K-04` chưa thể ra cửa, nhưng điều phối muốn cho `K-05` đi trước.

Không nên giải quyết bằng cách giảm “số kiện của `VD-303`” từ hai xuống một rồi giữ nguyên tất cả trạng thái khác. Cách đó làm mất dấu `K-04`, khiến đầu nhận có thể tưởng vận đơn đã đủ.

Một quyết định xuất một phần cần xác định:

- Những kiện được phép đi: chỉ rõ `K-05`.
- Những kiện không đi: `K-04` và nơi tiếp tục giữ.
- Đơn/vận đơn còn nghĩa vụ gì; trạng thái tổng hợp phải là chưa hoàn tất hoặc xuất một phần theo bộ trạng thái đã thống nhất.
- Chuyến của phần còn lại, hoặc người chịu trách nhiệm lập kế hoạch tiếp.
- Điều chỉnh chứng từ và thông tin gửi xuống đầu nhận; không để bảng kê ghi “đủ 2 kiện”.
- Ảnh hưởng tới giá trị hàng, thu hộ, điều kiện nhận hàng và chính sách trả lại nếu có.
- Người duyệt, lý do, mốc hiệu lực và bằng chứng đầu nhận được thông tin cần thiết.

Nếu nghiệp vụ yêu cầu tách vận đơn hoặc lập chứng từ mới, phải hoàn thành quan hệ liên kết trước bàn giao. Nếu cho phép cùng vận đơn đi nhiều chuyến, bảng theo dõi phải phân biệt từng kiện và từng lần bàn giao. Bài học không mặc định một trong hai phương án luôn đúng.

### Liên hệ tới giao một phần và COD

Giả định một phương án riêng cho `VD-303`: khoản phải thu 500.000 đồng được chủ hàng cho phép phân bổ rõ 200.000 đồng cho `K-05`, 300.000 đồng cho `K-04`; không có phí hay điều chỉnh khác. Cả việc xuất tách và giao/thu một phần đều đã được chấp thuận. Nếu `K-05` được giao trước, bằng chứng giao xác nhận đúng kiện và người nhận đã trả 200.000 đồng:

- Kết quả giao của `K-05` không làm `K-04` thành đã giao.
- 300.000 đồng của `K-04` là khoản chưa đến kết quả thu trong tình huống này, **không phải thiếu tiền nộp** của người giao `K-05`.
- Nếu bảng kê xác định người giao đã thu 200.000 đồng nhưng khoản nộp được đối soát chỉ là 180.000 đồng, chênh lệch cần xử lý là 20.000 đồng, không phải 320.000 đồng.
- Hai lần gửi cùng một biên nhận 200.000 đồng không làm tiền thu thành 400.000 đồng.

Phiếu đối chiếu cửa xuất chỉ chứng minh điều kiện trước bàn giao. Nó không thay thế bằng chứng giao hàng, biên nhận thu tiền hay bảng kê COD. Nếu chưa có chính sách phân bổ và quyền thu một phần, không được tự lấy một nửa giá trị vận đơn để gán cho một trong hai kiện.

## 7. Quét trùng, sai thứ tự và mất kết nối

### 7.1. Quét trùng có hai dạng khác nhau

**Gửi lại cùng sự kiện:** thiết bị mất kết nối rồi gửi lại bản tin có cùng mã sự kiện. Hệ thống phải nhận diện là một sự kiện nghiệp vụ, giữ dấu vết lần gửi lại nhưng không tăng số kiện.

**Hai thao tác quét khác nhau trên cùng kiện:** có thể là kiểm lại hợp lệ. Vẫn chỉ có một kiện trong tập hiện diện. Hai bản ghi được giữ để giải thích diễn biến, không nhất thiết xóa một bản ghi khỏi nhật ký.

Cần phân biệt thêm hai nhãn cùng ánh xạ một kiện sau thay nhãn với hai kiện vật lý bị dán cùng mã. Trường hợp thứ hai là xung đột nhận dạng, phải giữ và kiểm tra, không giải bằng phép loại trùng để cho xuất một kiện rồi bỏ quên kiện còn lại.

### 7.2. Không lấy thời điểm nhận bản tin làm trình tự vật lý tuyệt đối

Ví dụ giả định:

| Sự kiện | Thời điểm thao tác do thiết bị ghi | Thứ tự hệ thống nhận | Nội dung |
|---|---|---|---|
| `EV-11` | 08:10 | Nhận sau | `K-07` được đưa tới cửa `CX-02` |
| `EV-12` | 08:14 | Nhận trước | `K-07` được chuyển từ `CX-02` sang khu giữ |

Nếu bằng chứng và thứ tự nghiệp vụ đã được xác minh, bản `EV-11` tới muộn không được kéo vị trí hiện tại của `K-07` về cửa. Cần lưu cả thời điểm thao tác, thời điểm nhận và quan hệ chuyển vị trí. Nếu đồng hồ thiết bị sai hoặc hai nguồn xung đột, không tùy tiện sắp xếp chỉ bằng một cột thời gian; đưa kiện vào diện cần xác minh.

Khi tham chiếu [GS1 EPCIS 2.0](https://ref.gs1.org/standards/epcis/), phân biệt `eventTime` của sự kiện với `recordTime` ghi nhận tại kho dữ liệu và `readPoint` chỉ điểm ghi nhận. Đây là khái niệm hỗ trợ thiết kế bằng chứng; chuẩn không tự quyết định quyền xuất một phần hay thay thế việc xác minh khi đồng hồ và vị trí mâu thuẫn.

Báo cáo nên phân biệt “ảnh chụp đã chốt theo thông tin biết khi đó” với “trạng thái hiện tại sau khi bổ sung sự kiện muộn”. Bằng chứng muộn có thể tạo yêu cầu đối soát lại, không được âm thầm sửa biên bản đã ký để trông như thông tin luôn đúng từ đầu.

### 7.3. Mất kết nối không làm kiện tự biến mất hoặc tự đủ điều kiện

Thiết kế quy trình cần trả lời rõ:

| Câu hỏi | Ví dụ chính sách giả định |
|---|---|
| Có cho tiếp tục quét ngoại tuyến không? | Có, nhưng màn hình ghi “chờ đồng bộ”, chưa xác nhận máy chủ đã nhận |
| Có cho chốt xuất ngoại tuyến không? | Không theo luồng thường; chỉ dùng quy trình dự phòng được duyệt |
| Ai được duyệt dự phòng? | Vai trò giám sát được chỉ định, không phải mọi nhân viên quét |
| Bằng chứng dự phòng cần gì? | Danh sách kiện cụ thể, cửa/chuyến, người giao/nhận, lý do và mốc kiểm đếm |
| Sau khi có mạng thì sao? | Hợp nhất sự kiện, xử lý trùng/xung đột và đối soát với biên bản dự phòng |

Nếu không có quyền hoặc bằng chứng dự phòng, giữ trạng thái chưa chốt và báo người chịu trách nhiệm. Không giả báo đã đồng bộ để cho xe rời kho. Nếu có quy trình dự phòng hợp lệ, ghi đúng thực tế đã bàn giao theo quy trình đó và đánh dấu phần cần đối soát, không ghi lùi mốc để che việc mất kết nối.

## 8. Quy tắc nghiệp vụ có thể kiểm thử

Các quy tắc sau là một bộ mẫu cho tình huống học tập. Khi đặc tả thực tế, cần chốt vai trò có quyền và điều kiện áp dụng cụ thể.

| Mã | Quy tắc | Kết quả phải quan sát được |
|---|---|---|
| `DX-R01` | Đối chiếu theo mã kiện ổn định và phiên bản danh sách | Cùng tổng số nhưng khác mã vẫn báo thiếu/ngoài danh sách |
| `DX-R02` | Một kiện chỉ đóng góp một đơn vị vào số kiện hiện diện của một cửa | Quét lại không tăng số kiện |
| `DX-R03` | Kiện không nhận diện được hoặc xung đột vị trí chưa giải quyết không được vào tập được xuất | Có lý do chặn và nhiệm vụ kiểm tra |
| `DX-R04` | Kiện có lệnh giữ còn hiệu lực không được bàn giao theo luồng thường | Quét đúng cửa vẫn không bỏ qua lệnh giữ |
| `DX-R05` | Nhóm bắt buộc đủ kiện không được tự xuất phần còn lại khi thiếu | Phải bổ sung kiện hoặc có phê duyệt tách hợp lệ |
| `DX-R06` | Điều chỉnh danh sách phải có phiên bản và thẩm quyền | Giữ được kết quả đối chiếu trước/sau điều chỉnh |
| `DX-R07` | Sự kiện đến muộn không tự ghi đè trạng thái vật lý mới hơn đã được xác minh | Có lịch sử và cơ chế xử lý xung đột |
| `DX-R08` | Chốt tại cửa không đồng nghĩa bên vận chuyển đã nhận | Báo cáo riêng hiện diện, lên phương tiện và chấp nhận |
| `DX-R09` | Xuất/giao một phần không xóa nghĩa vụ của phần còn lại | Truy ra kiện chưa đi, chưa giao và người tiếp tục xử lý |
| `DX-R10` | Bằng chứng thu tiền và tiền nộp được đối soát độc lập với hiện diện tại cửa | Không phát sinh số tiền thu chỉ vì đã quét xuất |

### Tiêu chí nghiệm thu tiêu biểu

**AC-01: Cùng số lượng nhưng khác danh tính**

- Cho trước danh sách `{A, B, C}`, không có lệnh giữ.
- Khi xác minh tại cửa thấy `{A, B, X}`.
- Thì kết quả báo thiếu `C`, ngoài danh sách `X`; không được hiển thị toàn đợt “đủ kiện” chỉ vì hai bên đều bằng ba.

**AC-02: Gửi lại sau mất mạng**

- Cho trước sự kiện `EV-A` xác nhận kiện `A` ở cửa đã được chấp nhận.
- Khi thiết bị gửi lại đúng `EV-A` hai lần nữa.
- Thì số kiện hiện diện của `A` vẫn là một, trạng thái không bị chuyển thêm, và có thể nhận biết các lần truyền lại khi kiểm tra nhật ký.

**AC-03: Nhóm thiếu kiện**

- Cho trước `VD-M` có `M1`, `M2`, chính sách cần đủ nhóm; chỉ `M1` có mặt.
- Khi nhân viên yêu cầu cho `M1` đi mà không có phê duyệt xuất một phần.
- Thì yêu cầu bị chặn hoặc chuyển luồng xin duyệt đúng quy trình; `M2` vẫn được theo dõi là phần thiếu, không tự chuyển thành đã bàn giao.

**AC-04: Sự kiện vị trí tới muộn**

- Cho trước đã xác minh kiện `A` rời cửa vào khu giữ sau một lần có mặt tại cửa.
- Khi bản tin cũ xác nhận có mặt tới hệ thống muộn.
- Thì vị trí hiện tại không quay về cửa; nếu không đủ bằng chứng sắp thứ tự, kiện bị đánh dấu xung đột và không được tự chốt xuất.

**AC-05: Bên nhận chấp nhận khác với danh sách cửa**

- Cho trước sáu kiện đủ điều kiện tại cửa.
- Khi bên nhận chỉ chấp nhận năm kiện và từ chối một kiện được chỉ rõ.
- Thì bằng chứng bàn giao ghi năm kiện nhận, một kiện chưa nhận, lý do và bên đang giữ; không được lấy số sáu của cửa để ghi đè kết quả thực nhận.

**AC-06: Dữ liệu COD gửi trùng**

- Cho trước biên nhận `TT-01` thể hiện đã thu 200.000 đồng cho một phần giao được phép; khoản nộp đã đối soát là 180.000 đồng, không có phí hay điều chỉnh.
- Khi cùng biên nhận được gửi lại.
- Thì tiền thu vẫn là 200.000 đồng và chênh lệch nộp vẫn là 20.000 đồng; phần hàng chưa giao được theo dõi riêng, không bị tính thành tiền đã thu.

## 9. Thông tin cần có trên phiếu đối chiếu và báo cáo

Một phiếu đối chiếu hữu ích phải cho người vận hành hành động được ngay, đồng thời cho phép truy lại tại sao đã cho hàng rời kho.

### 9.1. Phần đầu và chi tiết

- Mã đợt xuất, phiên bản danh sách, cửa/làn, chuyến, đối tác nhận.
- Mốc bắt đầu kiểm, mốc chốt, người kiểm và người duyệt ngoại lệ nếu có.
- Số kiện dự kiến và số kiện xác minh; không chỉ có tổng mà phải mở được danh sách mã.
- Với từng kiện: đơn/vận đơn liên quan, vị trí được xác minh, bằng chứng tham chiếu, cờ giữ, điều kiện nhóm, kết quả cho phép xuất.
- Ngoại lệ còn mở: loại, người xử lý, việc tiếp theo và trạng thái khép.
- Kết quả lên phương tiện và kết quả bên nhận chấp nhận được liên kết về đúng phiếu, không trộn vào cột “có mặt”.

Có thể dùng các cột trạng thái độc lập thay vì tạo một danh sách trạng thái tổng hợp rất dài. Ví dụ một kiện có `hiện diện = có`, `giữ = có`, `cho phép xuất = không`. Cách này giải thích được tại sao kiện đang ở cửa mà vẫn chưa được đi.

### 9.2. Chỉ số cần đọc cùng mẫu số

Giả định trong lần kiểm đầu của `DX-17`:

- Khớp danh tính có mặt: `|E ∩ O| / |E| = 5/6`.
- Ứng viên chưa bị giữ: `|L| / |E| = 4/6`.
- Được phép đi theo chính sách đủ nhóm hiện tại: `3/6`.
- Ngoài danh sách: một kiện, không cộng kiện này vào tử số hoàn tất.

Không gọi cả ba tỷ lệ trên cùng tên “tỷ lệ đủ hàng”. Cũng không làm tròn phần trăm rồi dùng nó để ra quyết định cho một kiện cụ thể. Kết quả chi tiết theo danh tính mới là căn cứ xử lý.

## Lỗi thường gặp và cách sửa

| Lỗi / biểu hiện sai | Hệ quả vận hành | Cách sửa cụ thể |
|---|---|---|
| So “6 đã đóng gói = 6 ở cửa” rồi cho xuất | Một kiện ngoài danh sách bù số cho kiện thiếu, dẫn tới giao nhầm | So từng danh tính: với `DX-17` phải báo thiếu `K-04`, thừa `K-09` dù tổng bằng nhau |
| Đếm mọi dòng nhật ký như một kiện | Quét lại sau mất mạng làm số hiện diện vượt số vật lý | Loại trùng lần gửi theo định danh sự kiện, gom hiện diện theo mã kiện ổn định và vẫn giữ lịch sử kiểm lại |
| Quét đúng cửa tự động xóa lệnh giữ | Kiện sai nhãn/hỏng bao bì được chuyển cho vận chuyển khi chưa xử lý | Giữ cột hiện diện và cờ giữ độc lập; chỉ vai trò được duyệt mới gỡ giữ sau kiểm lại |
| Lấy bản tin nhận cuối làm vị trí mới nhất | Sự kiện cũ tới muộn kéo kiện từ khu giữ về cửa trên hệ thống | Dựa trên thứ tự nghiệp vụ đã xác minh; nếu thiếu bằng chứng thì gắn xung đột và chặn chốt, không đoán |
| Xóa kiện chưa ra cửa khỏi danh sách để chốt đủ | Mất nghĩa vụ kiện còn lại và không truy được lý do đổi chuyến | Điều chỉnh có phiên bản, người duyệt và kế hoạch tiếp; giữ ảnh chụp trước điều chỉnh |
| Cho một kiện đi riêng rồi hoàn tất cả vận đơn | Đầu nhận không biết còn thiếu; COD của phần còn lại bị gộp sai | Chỉ tách khi có quyền, ghi phần đi/phần giữ, trạng thái tổng hợp chưa hoàn tất và phân bổ COD được chủ hàng chấp thuận |
| Lấy số đủ tại cửa làm số đã bàn giao hoặc đã thu tiền | Chuyển trách nhiệm và ghi tiền thu khi bên nhận chưa chấp nhận hoặc chưa có biên nhận | Đối chiếu riêng bằng chứng hiện diện, lên xe, ký nhận, giao hàng và thu/nộp COD; phần nào thiếu bằng chứng phải để chưa xác nhận |

## Bài thực hành

Các bài dưới đây độc lập với nhau. Không cộng số kiện hoặc số tiền giữa các bài.

### Bài thực hành 1. Nhiều bản tin hơn số kiện

Đợt `BT-01` có danh sách kỳ vọng `{P1, P2, P3, P4, P5}`. Mỗi kiện thuộc một vận đơn độc lập nên không có điều kiện đủ nhóm. Không cho phép xuất kiện ngoài danh sách.

Nhật ký thô có bảy dòng: quét `P1`; quét `P2`; gửi lại cùng sự kiện của `P2`; quét `P3`; kiểm lại `P3` bằng sự kiện khác; quét `P5`; quét `PX`. Sau kiểm tra vật lý, xác nhận `P1`, `P2`, `P3`, `P5`, `PX` đều có mặt đúng cửa. `P5` đang có lệnh giữ còn hiệu lực, `P4` chưa ra cửa. Không có sự kiện rời cửa nào.

Yêu cầu:

1. Lập `E`, `O`, nhóm thiếu, nhóm ngoài danh sách và nhóm có mặt bị giữ.
2. Có bao nhiêu kiện thuộc tập `L`?
3. Vì sao cả “bảy lượt quét” và “năm kiện có mặt” đều không phải số kiện được phép xuất?

### Bài thực hành 2. Hai kiện chung vận đơn, chỉ một kiện ra cửa

`VD-B` gồm `B1`, `B2`, tổng phải thu COD 450.000 đồng. Tại cửa chỉ có `B1`; `B2` được xác minh đang ở khu đóng gói lại. Chính sách mặc định yêu cầu đủ hai kiện.

Ban đầu chưa có quyền xuất một phần. Sau đó người điều phối có quyền duyệt một phương án tách: `B1` đi chuyến hiện tại, `B2` được lập kế hoạch cho chuyến sau. Chủ hàng cũng đã chấp thuận giao/thu một phần, với phần COD của `B1` là 150.000 đồng, `B2` là 300.000 đồng. Không có phí hay điều chỉnh khác. Sau khi `B1` được giao, bằng chứng giao và biên nhận xác nhận đã thu 150.000 đồng; cùng biên nhận được gửi hai lần. Khoản nộp được đối soát là 140.000 đồng.

Yêu cầu:

1. Trước phê duyệt, `B1` có được đi không? Sau phê duyệt, thông tin nào phải được giữ về `B2`?
2. Có được ghi `VD-B` đã hoàn tất toàn bộ không?
3. Tính tiền đã thu duy nhất, khoản chưa đến kết quả thu của phần còn lại và chênh lệch nộp của phần đã thu.

### Bài thực hành 3. Sự kiện cũ đến sau và bằng chứng bàn giao

Danh sách `BT-03` kỳ vọng `{Q1, Q2, Q3}`, mỗi kiện thuộc một vận đơn độc lập. Giả định thứ tự thao tác đã được giám sát xác minh, không có vấn đề đồng hồ:

- `Q1` được xác nhận tại cửa lúc 09:00, sự kiện đến hệ thống lúc 09:01.
- `Q2` được xác nhận tại cửa lúc 09:02, sự kiện bị giữ trên thiết bị đến 09:20 mới gửi lên.
- `Q2` rời cửa vào khu giữ lúc 09:07; sự kiện rời cửa đến hệ thống lúc 09:08. `Q2` chưa quay lại.
- `Q3` được xác nhận tại cửa lúc 09:05, không có sự kiện rời đi trước khi chuyển lên xe.
- Phiếu kiểm lúc 09:10 ghi `Q1`, `Q3` đủ điều kiện; `Q2` nằm ở khu giữ.
- Bên vận chuyển ký nhận đúng `Q1`, `Q3` lúc 09:15. Không có phê duyệt hoặc bằng chứng nhận `Q2`.

Yêu cầu:

1. Tại mốc kiểm 09:10, kiện nào được xác minh ở cửa và kiện nào thiếu so với danh sách?
2. Sau khi bản tin cũ của `Q2` đến lúc 09:20, có được chuyển vị trí hiện tại của `Q2` về cửa không?
3. Có bao nhiêu kiện đã bàn giao theo bằng chứng? Cần tiếp tục xử lý điều gì?

### Bài thực hành 4. Thay phiên bản và chốt trong chế độ dự phòng

Đợt `BT-04`, cửa `CX-04`, danh sách `v1={T1,T2,T3}`. Ban đầu mỗi kiện thuộc một vận đơn độc lập, không có COD. Sau đóng gói lại, quyết định được duyệt `QD-04` vô hiệu hóa kiện cũ `T3`, thay bằng hai kiện `T31,T32` của cùng vận đơn cũ và tạo danh sách hiệu lực `v2={T1,T2,T31,T32}`. Hai kiện mới phải đi đủ nhóm. Cả bốn kiện của `v2` đã được kiểm đếm vật lý tại đúng cửa; không có lệnh giữ. Nhật ký cục bộ còn một lượt quét nhãn `T3`, nhưng không tồn tại thêm kiện vật lý `T3`.

Thiết bị mất mạng trước chốt. Chính sách không cho chốt thường khi chưa đồng bộ, nhưng giám sát có quyền dùng biên bản dự phòng ghi từng mã, cửa/chuyến, người giao/nhận, lý do và mốc kiểm. Giám sát phê duyệt quy trình dự phòng; bên vận chuyển thực tế nhận `T1,T31,T32`, từ chối `T2` do bao bì bị ướt khi chuyển lên xe. `T2` trở về khu giữ dưới trách nhiệm kho. Khi có mạng, bản tin cùng lần quét `T31` được gửi lại hai lần.

Yêu cầu:

1. Lập tập kỳ vọng và tập đủ điều kiện ở lần kiểm cửa trước khi phát sinh ướt bao bì. Giải thích cách xử lý nhãn `T3` mà không tạo kiện thừa giả.
2. Thiết kế ba dòng kết quả: lần kiểm cửa, bàn giao dự phòng, sau hợp nhất dữ liệu. Mỗi dòng phải ghi phiên bản, danh sách kiện, bằng chứng và phần còn mở.
3. Viết hai tiêu chí Cho trước–Khi–Thì: một cho gửi lại `T31`, một cho việc không ghi đè kết quả thực nhận bằng kết quả kiểm cửa. Nêu công việc tiếp theo với `T2` và cách giữ lịch sử `v1`.

<details>
<summary>Đáp án gợi ý bài thực hành 1–4</summary>

### Đáp án bài thực hành 1

1. Các tập đối chiếu theo danh tính:

```text
E = {P1, P2, P3, P4, P5}
O = {P1, P2, P3, P5, PX}
Thiếu = {P4}
Ngoài danh sách = {PX}
Có mặt bị giữ = {P5}
L = {P1, P2, P3}
```

2. `|L| = 3`, gồm `P1`, `P2`, `P3`; ba kiện này đủ điều kiện theo các giả định đã cho vì mỗi kiện thuộc một vận đơn độc lập và không bị giữ.
3. Bảy bản tin bao gồm lần gửi lại và lần kiểm lại; năm kiện có mặt lại bao gồm kiện ngoài danh sách và kiện bị giữ. Cả hai con số đều không thay thế tập danh tính đủ điều kiện. Đề chưa cung cấp bằng chứng bên vận chuyển nhận nên chưa thể nói đã bàn giao ba kiện.

### Đáp án bài thực hành 2

1. Trước phê duyệt, không cho `B1` đi riêng theo chính sách mặc định. Sau phê duyệt phải lưu rõ phần đi `B1`, phần chưa đi `B2`, vị trí và người chịu trách nhiệm `B2`, chuyến dự kiến tiếp theo, quyết định tách cùng chứng từ/thông tin cập nhật liên quan.
2. Không được ghi `VD-B` hoàn tất toàn bộ vì `B2` còn chưa giao; trạng thái tổng hợp phải bảo toàn nghĩa vụ phần còn lại.
3. Tách ba khoản tiền theo bằng chứng:

   - Tiền đã thu duy nhất: 150.000 đồng, không phải 300.000 đồng.
   - Phần COD của `B2` chưa đến kết quả thu: 300.000 đồng.
   - Chênh lệch nộp của số đã thu: `150.000 − 140.000 = 10.000 đồng`.

Không cộng 300.000 đồng chưa thu của `B2` vào chênh lệch nộp của người đã giao `B1`. Các phép tính chỉ đúng với giả định không có phí, hoàn tiền hay điều chỉnh khác trong đề.

### Đáp án bài thực hành 3

1. Ở lần kiểm 09:10, tập có mặt đã xác minh là `{Q1, Q3}`; `Q2` thiếu tại cửa và có vị trí đã biết là khu giữ, không phải chưa rõ đang ở đâu.
2. Không được chuyển vị trí hiện tại của `Q2` về cửa. Bản tin cũ chỉ bổ sung lịch sử có mặt trước khi rời cửa, không làm mất sự kiện rời sau đó vì thứ tự nghiệp vụ đã được xác minh.
3. Có hai kiện đã được bên vận chuyển ký nhận: `Q1`, `Q3`. `Q2` chưa bàn giao, cần được xử lý lý do giữ rồi lập phương án xuất tiếp hoặc điều chỉnh kế hoạch có thẩm quyền. Phiếu và trạng thái đợt phải thể hiện phần còn lại; không tự tăng số đã bàn giao lên ba sau khi nhận bản tin muộn.

### Đáp án bài thực hành 4

1. Dùng `v2`: `E=O=L={T1,T2,T31,T32}` ở lần kiểm đã cho; cả hai kiện mới đều có mặt nên nhóm thay thế đủ. `T3` là nhận dạng đã vô hiệu hóa, không phải một kiện vật lý thứ năm. Giữ bản tin nhãn cũ để truy vết việc đóng gói lại, liên kết `QD-04` và không suy từ nó ra có mặt hay cho xuất. Nếu phát hiện một kiện vật lý mang nhãn cũ thật thì phải giữ xác minh, không áp dụng kết luận “chỉ là bản tin cũ”.
2. Đầu ra tối thiểu:

   | Mốc | Phiên bản | Kết quả theo mã kiện | Bằng chứng và phần còn mở |
   |---|---|---|---|
   | Kiểm cửa | `v2` | Bốn kiện `T1,T2,T31,T32` đủ điều kiện tại mốc kiểm | Kiểm đếm vật lý + quyết định `QD-04`; chưa có xác nhận máy chủ và chưa có kết quả nhận |
   | Bàn giao dự phòng | `v2` | Nhận `T1,T31,T32`; không nhận `T2` | Phê duyệt giám sát + biên bản theo chính sách; `T2` ở khu giữ, kho xử lý bao bì; chờ hợp nhất dữ liệu |
   | Sau hợp nhất | `v2` | Vẫn chỉ ba kiện đã nhận; `T2` chưa chuyển trách nhiệm | Liên kết nhật ký, biên bản dự phòng, dấu vết truyền lại; khép việc đồng bộ sau đối soát, chưa khép ngoại lệ `T2` |

   Mất mạng không làm phủ nhận bàn giao dự phòng đã có thẩm quyền và bằng chứng; cũng không cho phép hiển thị đã đồng bộ trước khi máy chủ thực nhận dữ liệu.
3. Hai tiêu chí mẫu:

   - **Gửi lại:** Cho trước sự kiện kiểm `T31` đã được hợp nhất một lần; khi gửi lại cùng định danh hai lần; thì `T31` vẫn chỉ là một kiện, số đã nhận vẫn bằng ba và tra được dấu vết truyền lại. Vì số bản tin không phải số đơn vị vật lý.
   - **Không ghi đè:** Cho trước kiểm cửa bốn kiện và biên bản dự phòng chỉ nhận `T1,T31,T32`; khi đồng bộ toàn bộ dữ liệu; thì ảnh chụp kiểm cửa vẫn là bốn, nhưng danh sách đã bàn giao vẫn chỉ ba, với `T2` ở khu giữ. Vì hai bằng chứng nói về hai mốc và hai điều kiện khác nhau.

   Với `T2`, kho ghi người xử lý, kiểm tra/thay bao bì theo quyền rồi lập kế hoạch xuất tiếp và kiểm lại. Giữ `v1`, quan hệ `T3→T31,T32`, quyết định `QD-04` cùng kết quả tham chiếu từng phiên bản; không sửa `v1` thành `v2` để mất dấu cấu hình cũ.

</details>

## Câu hỏi tự kiểm tra

1. Tại sao “đơn đã đóng gói” không phải đơn vị đếm đủ tin cậy cho cửa xuất của chuyến?
2. Một kiện có thể vừa thiếu tại cửa vừa thuộc danh sách giữ không? Có được cộng hai cột đó để suy ra hai kiện lỗi không?
3. Vì sao tập ứng viên `L` có thể lớn hơn tập được phép bàn giao dù không có kiện bị giữ nào trong `L`?
4. Hai sự kiện quét khác nhau của cùng kiện có nhất thiết phải xóa một sự kiện không? Khi nào việc loại trùng lại che một lỗi nhận dạng nghiêm trọng?
5. Một phiếu cửa xuất có thay thế bằng chứng giao thành công và bảng kê COD được không? Cần kiểm gì nếu kiện đi trước chỉ mang một phần khoản thu?
6. Khi dữ liệu đến muộn mâu thuẫn với biên bản đã ký, nên âm thầm sửa biên bản cũ hay mở đối soát? Vì sao?

<details>
<summary>Đáp án gợi ý câu hỏi tự kiểm tra 1–6</summary>

1. Một đơn có thể có nhiều kiện nằm ở nhiều vị trí hoặc thuộc các phương án vận chuyển khác nhau. Phải đối chiếu từng mã kiện theo cửa/chuyến và danh sách hiệu lực; trạng thái đóng gói chỉ chứng minh công đoạn chuẩn bị, không chứng minh hiện diện.
2. Có. “Thiếu” mô tả chưa xác minh ở cửa, còn “giữ” mô tả điều kiện được phép đi. Hai nhãn có thể cùng thuộc một kiện nên cộng cơ học sẽ đếm lặp; cần danh tính và quy tắc giao/loại trừ của các tập.
3. `L` chỉ loại các kiện không khớp hiện diện hoặc còn lệnh giữ. Điều kiện cấp nhóm vẫn có thể chặn một thành viên khi thiếu kiện cùng vận đơn; chỉ đủ nhóm hoặc có quyết định tách hợp lệ mới cho phép đi.
4. Không, hai thao tác có thể là kiểm lại hợp lệ và cần giữ lịch sử, nhưng chỉ đếm một kiện hiện diện. Nếu hai kiện vật lý bị dán cùng mã, gom theo mã mà không xác minh sẽ che mất một kiện; phải chặn và giải quyết danh tính trước xuất.
5. Không, ba loại bằng chứng xác nhận ba nghiệp vụ khác nhau. Trước thu một phần phải kiểm quyền xuất/giao/thu một phần và phân bổ COD đã được chấp thuận; khi đối soát phải tách tiền chưa thu của phần còn lại khỏi chênh lệch tiền đã thu so với tiền nộp.
6. Mở đối soát và liên kết bằng chứng bổ sung, giữ được bản đã ký cùng thay đổi có thẩm quyền. Bản tin muộn có thể làm rõ lịch sử hoặc chỉ ra sai lệch, nhưng sửa âm thầm sẽ mất dấu ai xác nhận điều gì ở thời điểm trước.

</details>

## Checklist nghiệm thu

- [ ] Danh sách kỳ vọng chỉ rõ đợt, cửa/chuyến, phiên bản hiệu lực và từng mã kiện, không lấy mọi đơn đã đóng gói trong kho.
- [ ] Đối chiếu phát hiện trường hợp cùng tổng số nhưng khác danh tính, chỉ ra đủ kiện thiếu và ngoài danh sách.
- [ ] Quét lại cùng sự kiện và kiểm lại cùng kiện đều không tăng số kiện; hai kiện trùng mã bị chặn để xác minh.
- [ ] Bằng chứng hiện diện kiểm được đúng cửa, mốc chốt và việc kiện rời làn sau quét; xung đột chưa xử lý không được tự thông qua.
- [ ] Kiện có mặt nhưng bị giữ không được cho xuất khi chưa có người đủ quyền gỡ giữ và bằng chứng kiểm lại.
- [ ] Điều kiện đủ nhóm và phê duyệt xuất tách chỉ rõ phần đi/phần còn lại, trách nhiệm tiếp theo và trạng thái chưa hoàn tất tương ứng.
- [ ] Đóng gói lại hoặc chuyển chuyến giữ quan hệ kiện cũ/mới, quyết định và lịch sử các phiên bản kế hoạch.
- [ ] Sự kiện cũ đến muộn không ghi đè vị trí mới hơn đã xác minh; trường hợp không sắp được thứ tự có luồng đối soát.
- [ ] Khi mất mạng, phân biệt chờ đồng bộ với bàn giao dự phòng đã được duyệt; hợp nhất không đếm lặp và không sửa lùi chứng từ.
- [ ] Báo cáo tách số tại cửa, số lên phương tiện và số bên nhận chấp nhận; kiện bị từ chối còn rõ vị trí và bên chịu trách nhiệm.
- [ ] Phiếu cửa không tự sinh trạng thái giao thành công hoặc tiền COD; thu/giao một phần có phân bổ được duyệt và đối soát tiền theo bằng chứng riêng.

## Kết luận

Đối chiếu tại cửa xuất là đối chiếu **danh tính kiện, vị trí đã xác minh, phiên bản kế hoạch và quyền cho xuất**, không chỉ là so hai tổng số. Một đơn đóng gói xong chưa chứng minh mọi kiện đã ra cửa; một kiện ở cửa chưa chứng minh đã lên xe; một kiện lên xe chưa chứng minh đã giao thành công hoặc đã thu tiền.

Khi đặc tả đúng, mỗi chênh lệch đều chỉ ra được kiện nào, bằng chứng nào, ai tiếp tục xử lý và điều kiện nào mới cho phép chuyển trách nhiệm. Đó là nền tảng để các công đoạn trung chuyển, giao nhận, COD và hoàn hàng không phải suy đoán lại điều đã xảy ra ở cửa kho.

## Tài liệu tham khảo

1. [GS1 Việt Nam — Mã Công-ten-nơ vận chuyển theo Sê-ri (SSCC)](https://gs1.gov.vn/vi/standards/identify/sscc). Tra cứu định danh từng đơn vị logistics và cách liên kết đơn vị vật lý với dữ liệu vận chuyển; không nhầm mã kiện với mã đơn hoặc số lượt quét.
2. [GS1 — EPCIS Standard 2.0](https://ref.gs1.org/standards/epcis/). Tra cứu các trường `eventTime`, `recordTime`, `readPoint` và `bizLocation` để đặc tả bằng chứng diễn biến/vị trí, đặc biệt khi bản tin đến muộn. Quy tắc cho xuất và quyền duyệt trong bài là chính sách tình huống, không phải điều khoản mặc định của EPCIS.
3. [Microsoft Learn — Warehouse handling of outbound loads](https://learn.microsoft.com/en-us/dynamics365/supply-chain/warehousing/outbound-load-handling). Đối chiếu một luồng WMS chính thức từ lập đợt xuất, xử lý kho đến xác nhận xuất và chứng từ; dùng làm ví dụ phân tách các bước, không mặc định mọi kho dùng cùng trạng thái hay cấu hình phần mềm.
