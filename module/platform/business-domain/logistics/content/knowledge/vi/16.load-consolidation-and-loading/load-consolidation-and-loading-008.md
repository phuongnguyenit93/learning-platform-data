# Chuyển một phần hàng sang chuyến khác mà không mất dấu vết

> **Trọng tâm bài học:** Phân tích việc chuyển một tập mã kiện giữa hai chuyến để luôn xác định được hàng ở đâu, ai đang giữ và chứng từ nào chứng minh từng bước. **Nguyên tắc cốt lõi:** Tách kế hoạch khỏi thực xếp, bảo toàn danh tính kiện và lịch sử bàn giao; chỉ hoàn tất phần đã đủ bằng chứng, không tạo thêm lần giao hoặc nghĩa vụ COD từ việc đổi chuyến.

## Mục tiêu học tập

- Phân biệt phạm vi chuyển theo kiện với thay đổi ở cấp đơn hàng, vận đơn và lần giao.
- Thiết kế luồng chuyển có kiểm soát từ phê duyệt, dỡ nguồn, bàn giao đến xếp đích và chốt bảng kê.
- Tính toán tập kiện, tải thực xếp và phần tải giữ chỗ ở từng giai đoạn chuyển tiếp.
- Xử lý quét trùng, cập nhật sai thứ tự, mất kết nối và hủy sau khi đã dỡ mà không xóa dấu vết.
- Viết quy tắc và tiêu chí nghiệm thu kiểm chứng được bằng nhật ký quét, biên bản bàn giao, bằng chứng giao hàng và bảng kê COD.

Trong gom chuyến và xếp tải, kế hoạch ban đầu thường phải điều chỉnh vì xe thiếu chỗ, hàng đến muộn, thay đổi tuyến hoặc cần giữ một số kiện để kiểm tra. Bài toán không chỉ là sửa mã chuyến trên màn hình. Hệ thống phải trả lời được: **kiện nào đã rời chuyến cũ, đang nằm ở đâu, ai giữ, đã lên chuyến mới hay chưa và việc chuyển ảnh hưởng gì đến cam kết giao hàng, chứng từ, COD**.

Bài này tập trung vào phân tích nghiệp vụ logistics khi chuyển **một tập con các kiện** từ chuyến nguồn sang chuyến đích. Mọi mã và số liệu trong ví dụ đều là dữ liệu giả định để học; quy trình phê duyệt cụ thể phải được xác nhận tại đơn vị vận hành.

## 1. Xác định đúng đối tượng được chuyển

### 1.1. Không dùng “đơn hàng” thay cho mọi đối tượng

| Đối tượng | Ý nghĩa trong bài toán | Điều cần giữ khi chuyển chuyến |
|---|---|---|
| Đơn hàng | Yêu cầu thương mại hoặc yêu cầu thực hiện dịch vụ; có thể tạo nhiều kiện | Mối liên hệ với các kiện, cam kết giao và nghĩa vụ thu tiền |
| Kiện hàng | Đơn vị vật lý có mã nhận diện riêng để quét, xếp, dỡ và bàn giao | Danh tính kiện, vị trí thực tế và chuỗi trách nhiệm |
| Vận đơn | Hồ sơ vận chuyển theo mô hình doanh nghiệp; có thể liên kết một hoặc nhiều kiện | Liên kết với kiện và toàn bộ các chặng vận chuyển liên quan |
| Chuyến | Một lần tổ chức vận chuyển trên phương tiện, tuyến và hành trình cụ thể | Danh sách dự kiến, danh sách thực xếp, phiên bản bảng kê và các lần bàn giao |
| Lần giao | Một lần thực hiện giao đến người nhận theo quy tắc nghiệp vụ | Kết quả, lý do không thành công, bằng chứng giao và số tiền thực thu nếu có |

Chuyển kiện giữa hai chuyến trung chuyển **không tự tạo một lần giao thất bại**, không tự sinh bằng chứng giao hàng và không mặc nhiên làm đơn hàng hoàn tất. Một vận đơn có các kiện đi hai chuyến cần hiển thị rõ tiến độ theo từng kiện thay vì áp một trạng thái chung gây hiểu nhầm.

Ví dụ: đơn `DH-81`, vận đơn `VD-81` có ba kiện `K01`, `K02`, `K03`. Chuyển `K02`, `K03` từ `TA` sang `TB` không có nghĩa chuyển toàn bộ `DH-81`. `K01` vẫn thuộc luồng xử lý ban đầu.

### 1.2. “Một phần” có thể mang ba nghĩa khác nhau

- **Một số kiện trong vận đơn:** chọn danh sách mã kiện cụ thể. Đây là phạm vi chính của bài.
- **Một số kiện trong pallet hoặc bao gom:** có thể phải mở đơn vị gom, tách liên kết thành viên và lập lại đơn vị gom trước khi chuyển. Không được quét pallet rồi coi các kiện đã tách vẫn còn bên trong.
- **Một phần hàng bên trong một kiện:** không được giải quyết bằng cách nhập “0,5 kiện”. Nếu quy trình cho phép mở và đóng gói lại, phải có nghiệp vụ đóng gói lại riêng, tạo mã kiện mới và quan hệ nguồn gốc với kiện cũ; phần hàng, khối lượng và trách nhiệm phải đối soát được.

BA cần chốt rõ đơn vị nhỏ nhất được phép chuyển. Đối với quy trình quản lý theo kiện, yêu cầu chuyển phải chứa **tập mã kiện**, không chỉ có “chuyển 2 kiện” hay “chuyển 38 kg”. Số lượng và khối lượng là số tổng hợp để đối chiếu, không thay thế danh tính hàng.

## 2. Các bất biến phải được bảo vệ

Một quy trình giữ được dấu vết cần thỏa mãn đồng thời các điều kiện sau:

1. **Không mất và không sinh thêm kiện.** Tập kiện sau điều chỉnh bằng tập kiện trước điều chỉnh, trừ khi có nghiệp vụ riêng được ghi nhận như đóng gói lại hoặc xác nhận mất hàng.
2. **Không có hai vị trí thực tế cùng hiệu lực.** Một kiện không đồng thời được xác nhận đang trên `TA` và đang trên `TB`.
3. **Phân biệt kế hoạch và thực tế.** Giữ chỗ trên chuyến đích không phải bằng chứng kiện đã lên xe. Bỏ khỏi kế hoạch nguồn không phải bằng chứng kiện đã được dỡ.
4. **Lịch sử không bị viết lại.** Bảng kê cũ và nhật ký quét được bảo lưu; sửa sai bằng sự kiện điều chỉnh có lý do, người thực hiện và tham chiếu bản ghi cũ.
5. **Có người chịu trách nhiệm trong khoảng chờ.** Khi kiện ở khu chờ chuyển, cần biết vị trí kho và bên đã nhận giữ, ngay cả khi chưa được xếp lên chuyến đích.
6. **Không nhân đôi nghĩa vụ COD.** Thay đổi chuyến vận chuyển không tạo thêm số phải thu và cũng không chứng minh tiền đã được thu hoặc nộp.
7. **Trạng thái tổng hợp phải phản ánh phần chưa hoàn tất.** Một kiện đi chuyến mới không làm cả vận đơn trở lại điểm xuất phát; một kiện đến đích không làm tất cả các kiện được coi là đã đến.

Với tập kiện nguồn ban đầu `S`, tập được chuyển `M` và tập ở lại `R`:

```text
M là tập con của S
R = S trừ M
R và M không có phần tử chung
Hợp của R và M bằng S
```

Các đẳng thức này kiểm tra danh tính, không chỉ kiểm tra tổng số kiện. Hai danh sách đều có ba kiện nhưng thay nhầm một mã vẫn là sai.

## 3. Tách ba lớp thông tin để tránh “đổi mã chuyến là xong”

### 3.1. Kế hoạch vận chuyển

Cho biết kiện dự kiến đi chuyến nào và nguồn lực nào đã được giữ chỗ. Chuyến đích có thể đã chấp nhận nhu cầu tải trong khi kiện vẫn còn trên xe nguồn. Khi đó phải thể hiện là **dự kiến chuyển**, không phải **đã lên chuyến đích**.

### 3.2. Thực trạng vật lý

Cho biết bằng chứng gần nhất đã xác nhận kiện ở đâu: trên xe nguồn, khu chờ có mã vị trí, trên xe đích hay tại điểm bàn giao khác. Thực trạng này dựa trên quét mã, kiểm đếm và xác nhận bàn giao theo quy trình.

Nếu dữ liệu chưa đủ, dùng trạng thái ngoại lệ như “chờ xác minh vị trí”, giữ nguyên bằng chứng cuối cùng đã được xác thực và cảnh báo độ chưa chắc chắn. Không đoán vị trí mới chỉ vì kế hoạch đã đổi.

### 3.3. Trách nhiệm giữ hàng

Người đề xuất chuyển không nhất thiết là người đang giữ hàng. Chuỗi trách nhiệm có thể là:

```text
Tổ xếp chuyến nguồn
  → Nhân viên nhận tại khu chờ chuyển B-03
  → Tổ xếp chuyến đích
  → Người nhận bàn giao chuyến đích trước xuất phát
```

Mốc chuyển trách nhiệm phải được xác định rõ: bên nào giao, bên nào nhận, nhận những kiện nào và chứng từ hoặc bằng chứng nào xác nhận. Một lần quét nhận diện chỉ chứng minh thiết bị đọc được mã; có được xem là xác nhận bàn giao hay cần thêm xác nhận người nhận là quy tắc cần làm rõ.

Một kiện có thể đã có kế hoạch đi `TB` nhưng vẫn do kho giữ tại `B-03`. Giao diện phải cho người vận hành thấy cả hai sự thật này.

## 4. Luồng nghiệp vụ từ yêu cầu đến đối soát

```mermaid
flowchart TD
    A["Chọn nguồn, đích và tập mã kiện"] --> B["Kiểm tra tuyến, tải và quyền chuyển"]
    B --> C{"Đủ điều kiện?"}
    C -->|Không| D["Trả lý do theo từng kiện"]
    C -->|Có| E["Duyệt phạm vi và giữ chỗ đích"]
    E --> F{"Kiện đã thực xếp nguồn?"}
    F -->|Có| G["Dỡ nguồn và xác nhận bên nhận giữ"]
    F -->|Chưa| H["Bỏ kế hoạch nguồn, xác nhận nơi đang giữ"]
    G --> I["Bàn giao khu chờ hoặc trực tiếp cho tổ đích"]
    H --> I
    I --> J["Quét xếp đích và kiểm tra bằng chứng"]
    J --> K{"Chuỗi chứng cứ đã đủ?"}
    K -->|Chưa| L["Chờ đối soát, giao người xác minh"]
    L --> J
    K -->|Đủ| M["Chốt từng kiện và phát hành bảng kê điều chỉnh"]
```

Sơ đồ áp dụng riêng cho từng kiện trong tập được duyệt. Quét xếp đích đến trước dữ liệu dỡ nguồn đi vào nhánh chờ đối soát, không tự tạo vị trí thực tế thứ hai; nhánh chưa thực xếp nguồn không sinh sự kiện dỡ giả.

### Bước 1: Lập yêu cầu chuyển theo danh sách kiện

Điều phối viên chọn chuyến nguồn, chuyến đích, tập kiện, lý do và thời hạn cần xử lý. Hệ thống kiểm tra:

- Kiện có thuộc phạm vi nguồn không; đang dự kiến xếp hay đã thực xếp?
- Chuyến nguồn đã khóa bảng kê, niêm phong hoặc xuất phát chưa?
- Chuyến đích có cùng hướng đi hoặc đáp ứng được chặng cần vận chuyển không?
- Còn khả năng nhận tải và điều kiện bảo quản, kích thước, giờ cắt chuyến không?
- Kiện có bị giữ để kiểm tra, đã chuyển theo yêu cầu khác hoặc thuộc đơn vị gom không được mở không?
- Việc tách các kiện có vi phạm điều kiện “phải đi cùng” hoặc làm thay đổi cam kết giao không?

Yêu cầu không hợp lệ phải nêu rõ **kiện nào không đủ điều kiện và vì sao**. Không âm thầm bỏ kiện lỗi rồi báo cả yêu cầu thành công.

### Bước 2: Phê duyệt và giữ chỗ có điều kiện

Theo phân quyền của doanh nghiệp, người có quyền xác nhận chuyển và giữ tải dự kiến trên chuyến đích. Kết quả phê duyệt cần chốt đúng danh sách kiện và phiên bản dữ liệu đã xem xét.

Giữ chỗ ngăn phần tải này bị nhận cho yêu cầu khác, nhưng chưa cộng vào số **thực xếp** của `TB`. Nếu chuyến đích đổi xe hoặc đổi khả năng nhận tải trước khi xếp, phải kiểm tra lại; không dựa vĩnh viễn vào lần kiểm tra đầu tiên.

### Bước 3: Xác nhận kiện rời nguồn nếu đã xếp

- Nếu kiện mới ở danh sách dự kiến, hủy phân công kế hoạch nguồn có ghi lịch sử; không tạo sự kiện “dỡ xe” giả.
- Nếu kiện đã thực xếp, tổ nguồn xác nhận dỡ theo mã kiện và chuyến thực tế. Ghi nhận vị trí nhận tiếp theo và người nhận giữ.
- Nếu kiện nằm trong bao hoặc pallet, xác nhận mở và cập nhật thành viên theo quy trình trước khi kết luận kiện đã ra khỏi đơn vị gom.

Sau khi `K02` được dỡ và nhận tại `B-03`, số thực xếp của nguồn không còn tính `K02`; vị trí hiện tại là `B-03`, không phải “không có chuyến nên không biết ở đâu”.

### Bước 4: Nhận tại khu chờ và thực xếp lên đích

Kho hoặc tổ đích kiểm tra mã kiện, tình trạng bao bì, điểm đến và yêu cầu chuyển. Khi quét xếp lên `TB`, hệ thống xác nhận đó là đúng kiện được phép chuyển, nguồn đã giải phóng phù hợp và chuyến đích còn mở nhận tải.

Nếu bằng chứng dỡ nguồn chưa đến do mất kết nối, sự kiện xếp đích có thể được **tiếp nhận để chờ đối soát**, nhưng không tự động công nhận chuỗi chuyển hợp lệ. Quy trình cần nêu ai kiểm tra thực tế, điều kiện nào cho phép công nhận, và có chặn xuất phát hay không.

### Bước 5: Đối soát và chốt bảng kê

Đối chiếu ba danh sách:

1. Danh sách được phê duyệt chuyển.
2. Danh sách thực tế đã ra khỏi nguồn hoặc được hủy xếp nguồn hợp lệ.
3. Danh sách thực tế đã lên đích.

Chỉ hoàn thành đối với phần đã đủ điều kiện theo quy tắc. Kiện còn ở khu chờ tiếp tục là phần đang xử lý, không được giấu bằng một trạng thái hoàn thành chung.

Chốt hoặc phát hành lại bảng kê theo phiên bản. Bản đã giao cho tài xế cần được thay thế hoặc bổ sung bằng chứng điều chỉnh theo quy trình chứng từ. Không để màn hình kho dùng bản mới nhưng người vận chuyển vẫn giữ bản cũ mà không biết.

## 5. Điều kiện theo mốc vận hành của chuyến nguồn

| Mốc hiện tại | Cách xử lý nghiệp vụ | Bằng chứng cần có |
|---|---|---|
| Chưa thực xếp | Đổi phân công kế hoạch, giữ lại lịch sử | Yêu cầu chuyển, danh sách kiện và xác nhận điều chỉnh |
| Đã thực xếp, chưa khóa bảng kê | Dỡ kiện, bàn giao khu chờ, xếp lên đích | Quét dỡ, nhận giữ, quét xếp, bảng kê mới |
| Đã khóa bảng kê hoặc đã niêm phong | Luồng ngoại lệ có thẩm quyền; mở lại và chốt lại đúng quy trình | Lý do mở lại, người cho phép, thông tin niêm phong thay đổi nếu áp dụng, kiểm đếm lại |
| Đã xuất phát | Không sửa lùi thành “chưa xếp”; thực hiện bàn giao tại điểm được phép khi hàng thực sự đến đó | Chặng đã chạy, bằng chứng đến điểm bàn giao, dỡ và nhận giữa các bên |
| Chuyến đích đã đóng nhận hoặc xuất phát | Không cho xếp hồi tố để hợp thức hóa kế hoạch | Ngoại lệ cần xác minh hoặc chọn chuyến khác theo thẩm quyền |

Không coi việc sửa dữ liệu là thay thế cho thao tác vật lý. Nếu xe đã đi mà kiện thực tế vẫn nằm kho, đây là sai lệch giữa bảng kê và hàng, cần quy trình điều tra và sửa sai có dấu vết, không phải một lần chuyển thông thường.

## 6. Thiết kế trạng thái ở mức yêu cầu và từng kiện

### 6.1. Trạng thái yêu cầu chuyển

Một tập trạng thái tham khảo:

| Trạng thái | Ý nghĩa |
|---|---|
| Đề xuất | Đã có nhu cầu nhưng chưa có quyền thực hiện |
| Đã duyệt | Danh sách và điều kiện chuyển đã được chấp thuận |
| Đang thực hiện | Ít nhất một thao tác vật lý hoặc bàn giao đã bắt đầu |
| Chờ đối soát | Có thiếu bằng chứng, xung đột hoặc chênh lệch cần xử lý |
| Hoàn thành | Toàn bộ phạm vi hiện hành đã chuyển và đối soát đủ |
| Đã hủy trước thực hiện | Chưa có thay đổi vật lý; hủy yêu cầu và giải phóng giữ chỗ |
| Đóng có ngoại lệ | Không thể hoàn thành toàn bộ; phần thực hiện và phần xử lý tiếp đã được ghi rõ, có người chấp thuận |

“Đóng có ngoại lệ” không được dùng để xóa phần thiếu. Cần chỉ ra kiện nào chưa chuyển, đang ở đâu và đang thuộc yêu cầu xử lý nào.

### 6.2. Trạng thái theo dòng kiện

Yêu cầu chuyển hai kiện có thể có một kiện đã lên đích, một kiện còn chờ. Vì vậy mỗi dòng cần có tiến độ riêng, chẳng hạn:

```text
Đã duyệt chuyển
  → Đã ra khỏi nguồn / đã bỏ xếp nguồn hợp lệ
  → Đã nhận tại khu chờ
  → Đã thực xếp chuyến đích
  → Đã đối soát
```

Các nhánh không nên gộp máy móc. Kiện chưa từng lên xe nguồn không cần sự kiện dỡ. Kiện giao trực tiếp giữa hai tổ có thể không đi qua khu chờ, nhưng vẫn cần bằng chứng bên giao, bên nhận và vị trí bàn giao phù hợp.

Khi hủy sau khi đã dỡ, không quay trạng thái về “chưa từng xử lý”. Phải chọn một hành động mới: xếp lại nguồn nếu còn hợp lệ, giữ kho, hoặc chuyển sang chuyến khác. Mỗi hành động đều có lịch sử và người chịu trách nhiệm.

## 7. Dữ liệu tối thiểu để truy vết

### 7.1. Hồ sơ yêu cầu chuyển

| Nhóm dữ liệu | Trường hoặc nội dung cần làm rõ |
|---|---|
| Định danh | Mã yêu cầu chuyển, mã dòng kiện, mã kiện; liên kết đơn và vận đơn |
| Phạm vi | Chuyến nguồn, chuyến đích, chặng liên quan, đơn vị gom nếu có |
| Kiểm soát | Lý do, người đề xuất, người phê duyệt, danh sách được duyệt, thời hạn giữ chỗ |
| Tải | Khối lượng, thể tích hoặc loại tải dùng lập kế hoạch; đơn vị tính và nguồn số liệu |
| Thực tế | Mốc dỡ, vị trí chờ, mốc xếp, bên giao và bên nhận |
| Chứng từ | Bảng kê trước và sau điều chỉnh, biên bản bàn giao, tài liệu ngoại lệ |
| Kết quả | Tiến độ từng kiện, vấn đề chưa giải quyết và hành động tiếp theo |

Nếu cân lại cho ra khối lượng khác, giữ được số cũ, số mới, thời điểm cân và người xác nhận. Không sửa số tải để làm cho chuyến “vừa tải” mà không có căn cứ.

### 7.2. Nhật ký sự kiện quét và bàn giao

Mỗi sự kiện có tối thiểu:

- Mã sự kiện duy nhất, mã thao tác nghiệp vụ và mã yêu cầu chuyển liên quan.
- Mã kiện, loại sự kiện, chuyến liên quan và vị trí thao tác.
- Người hoặc tổ thực hiện, thiết bị hoặc nguồn ghi nhận; bên giao, bên nhận nếu là bàn giao.
- Thời điểm thao tác tại hiện trường và thời điểm hệ thống nhận dữ liệu.
- Kết quả kiểm tra: được chấp nhận, trùng, chờ xác minh hoặc bị từ chối cùng lý do.
- Tham chiếu bằng chứng và sự kiện bị điều chỉnh nếu có.

Không chỉ lưu “trạng thái cuối cùng”. Khi có tranh chấp, cần tái dựng được trước khi lên `TB`, kiện đã rời `TA` bằng bằng chứng nào. Thời điểm từ thiết bị là dữ kiện để kiểm tra, không phải căn cứ duy nhất nếu đồng hồ lệch hoặc nhật ký đến sai thứ tự.

Màn hình truy vết nên cho phép bắt đầu từ **mã kiện**, **vận đơn**, **chuyến** hoặc **yêu cầu chuyển**, rồi lần sang các bản ghi liên quan mà không phải đoán mã.

## 8. Ví dụ hoàn chỉnh: hai trong ba kiện đổi chuyến

### 8.1. Dữ kiện ban đầu

Đơn `DH-81`, vận đơn `VD-81` có ba kiện đã thực xếp lên `TA`:

| Kiện | Khối lượng | Quyết định |
|---|---:|---|
| K01 | 12 kg | Ở lại TA |
| K02 | 18 kg | Chuyển sang TB |
| K03 | 20 kg | Chuyển sang TB |
| **Tổng** | **50 kg** | **3 kiện** |

`TA` chưa xuất phát, chưa niêm phong. `TB` còn khả năng nhận thêm 45 kg theo giới hạn khối lượng đang xét, còn chỗ phù hợp theo thể tích và có tuyến phù hợp. Điều kiện dịch vụ cho phép các kiện đi khác chuyến; thời gian dự kiến mới vẫn đáp ứng cam kết trong tình huống này.

Nghĩa vụ COD của `DH-81` là **1.200.000 đồng**. Giả định doanh nghiệp yêu cầu giao đủ bộ và thu một lần khi hoàn tất giao đủ, không cho thu từng phần. Đây là quy tắc tình huống, không phải mặc định cho mọi đơn vị logistics.

Điều phối tạo yêu cầu `DC-018` chuyển đúng `K02`, `K03`. Tổng tải giữ chỗ là `18 + 20 = 38 kg`; khoảng còn lại theo giới hạn khối lượng là `45 − 38 = 7 kg`. Việc còn 7 kg không tự chứng minh còn chỗ cho mọi loại kiện khác.

### 8.2. Diễn biến và cách nhìn trạng thái

| Mốc | K02 | K03 | Yêu cầu DC-018 |
|---|---|---|---|
| Đã duyệt | Còn thực xếp trên TA, dự kiến TB | Còn thực xếp trên TA, dự kiến TB | Đã duyệt; giữ chỗ 38 kg |
| Dỡ và nhận tại B-03 | Khu chờ B-03, kho nhận giữ | Khu chờ B-03, kho nhận giữ | Đang thực hiện |
| Chỉ K02 đã lên TB | Thực xếp TB | Còn B-03 | Đang thực hiện; chưa hoàn thành toàn bộ |
| K03 lên TB và đối soát đủ | Thực xếp TB, đã đối soát | Thực xếp TB, đã đối soát | Hoàn thành |

Sau khi hai kiện đã dỡ, bảng kê thực xếp mới của `TA` chỉ còn `K01`. Trong khoảng `K03` chờ ở `B-03`, tổng quan toàn bộ hàng vẫn phải tìm được cả ba kiện:

```text
TA: K01 = 12 kg
TB: K02 = 18 kg
B-03: K03 = 20 kg
Tổng: 3 kiện = 50 kg
```

Khi chuyển xong:

```text
TA: {K01} = 12 kg
TB: {K02, K03} = 38 kg
Khu chờ: không còn kiện thuộc DC-018
Tổng: 3 kiện = 50 kg
```

Bảng kê ban đầu của `TA` vẫn được tra cứu như bản lịch sử, có liên kết đến bản điều chỉnh và `DC-018`. Lịch sử “đã xếp TA rồi dỡ TA” của `K02`, `K03` không bị xóa.

### 8.3. Chứng từ và COD trong ví dụ

Bảng kê vận chuyển sau điều chỉnh phân đúng `K01` cho `TA`, `K02`, `K03` cho `TB`. Chứng từ đích được ghi rõ là tiếp nhận một phần kiện của `VD-81`, không phải toàn bộ vận đơn đã di chuyển cùng chuyến.

COD vẫn chỉ là một nghĩa vụ 1.200.000 đồng. Nếu hai tuyến cùng nhìn thấy thông tin COD, cần thể hiện vai trò “tham chiếu”, “được giao thu” hoặc “chưa đủ điều kiện thu”, tránh cả hai cùng nhận là khoản phải thu độc lập.

Theo giả định thu đủ một lần, hai kiện đến trước chưa đủ điều kiện hoàn tất giao toàn bộ và thu 1.200.000 đồng. Bộ phận giao nhận phải xử lý điều phối giao đủ theo quy trình. Không tạo bằng chứng giao thành công chỉ từ quét xếp xe.

Nếu doanh nghiệp thực sự cho giao và thu từng phần, đó là quy tắc khác cần xác nhận: số tiền phân bổ, điều kiện nhận từng phần, số còn phải thu và cách ghi nhận bằng chứng giao theo kiện. Không tự chia COD theo số kiện hoặc theo khối lượng.

### 8.4. Sản phẩm đầu ra: bộ quy tắc và bằng chứng nghiệm thu DC-018

Đây là mẫu đặc tả nghiệp vụ có thể bàn giao cho đội triển khai; đầu vào là các dữ kiện ở mục 8.1, đầu ra gồm phạm vi được duyệt, trạng thái theo kiện và bộ chứng từ sau chuyển.

| Mã quy tắc | Điều kiện | Kết quả phải ghi nhận / quan sát được |
|---|---|---|
| DC-R1 | Duyệt DC-018 | Chốt M = {K02, K03}, R = {K01}; giữ chỗ TB 38 kg; chưa đổi thực xếp của hai xe |
| DC-R2 | Dỡ từng kiện khỏi TA và kho nhận giữ tại B-03 | Kiện không còn tính thực xếp TA; hiện bên giữ là kho tại B-03; liên kết được quét dỡ và xác nhận nhận |
| DC-R3 | Xếp đúng kiện lên TB, đủ chuỗi bằng chứng và tải hợp lệ | Tăng thực xếp TB theo khối lượng kiện đúng một lần, đồng thời chuyển phần giữ chỗ tương ứng sang thực xếp để không tính tải hai lần |
| DC-R4 | K02 đã xếp TB nhưng K03 còn B-03 | DC-018 đang thực hiện; TB có 18 kg thuộc yêu cầu và giữ chỗ còn 20 kg; kho tiếp tục chịu trách nhiệm K03 |
| DC-R5 | K02, K03 đều xếp và đối soát đủ | DC-018 hoàn thành; TA có K01/12 kg, TB có K02 và K03/38 kg; giữ chỗ của DC-018 về 0 kg |
| DC-R6 | Phát hành bảng kê mới và thông tin thu hộ | Giữ bản TA cũ với 3 kiện ở lịch sử, bản TA mới với K01 và bản TB mới với K02, K03; liên kết DC-018; COD vẫn một nghĩa vụ 1.200.000 đồng, chưa đủ điều kiện thu khi chưa giao đủ theo giả định |

**Tiêu chí nghiệm thu Given–When–Then:**

1. **AC-DC1:** Given cả ba kiện đã ở TA và DC-018 được duyệt, When K02 được dỡ, kho nhận rồi xếp TB còn K03 chỉ mới được kho nhận, Then màn hình truy vết phải cho thấy TA = {K01}, TB = {K02}, B-03 = {K03}; yêu cầu chưa hoàn thành và tổng danh tính vẫn đủ ba kiện.
2. **AC-DC2:** Given K02 đã có hiệu lực xếp TB, When cùng sự kiện được gửi lại hoặc có lần quét xếp mới nhưng không có dỡ tiếp theo, Then không tăng thêm 18 kg, không tạo bàn giao mới và vẫn tra được kết quả xử lý lần gửi lại.
3. **AC-DC3:** Given sự kiện xếp K03 đến trước bằng chứng dỡ nguồn, When dữ liệu chưa đủ xác minh, Then ghi chờ đối soát, không công nhận K03 đồng thời ở hai xe; chỉ ghi hiệu lực chuyển khi chuỗi bàn giao được xác thực theo thẩm quyền.
4. **AC-DC4:** Given hai kiện đã hoàn tất chuyển và các bảng kê mới đã phát hành, When tra VD-81 và nghĩa vụ COD, Then vẫn thấy K01 đi TA, K02/K03 đi TB, chưa có bằng chứng giao người nhận do thao tác trung chuyển và chỉ một nghĩa vụ COD 1.200.000 đồng.

**Hồ sơ hoàn tất cần bàn giao:** DC-018 với kết quả từng dòng; nhật ký dỡ–nhận–xếp có người giao nhận; đối chiếu ba tập được duyệt/ra nguồn/lên đích; bảng kê TA trước và sau cùng bảng kê TB mới đã được các bên liên quan xác nhận tiếp nhận. Nếu một kiện chưa đủ bằng chứng, hồ sơ giữ trạng thái đang thực hiện hoặc chờ đối soát đúng nguyên nhân, không phát hành kết quả hoàn thành toàn bộ.

### 8.5. Vì sao chọn thiết kế này và xử lý biên

- **Chốt tập mã thay vì tổng khối lượng:** 38 kg chỉ dùng kiểm tải; danh sách K02/K03 mới phát hiện được việc thay nhầm kiện có cùng cân nặng.
- **Tách tải giữ chỗ và thực xếp:** khi K02 lên xe, 18 kg chuyển từ giữ chỗ sang thực xếp, còn 20 kg dành cho K03. Nhờ vậy không vừa báo còn chỗ sai vừa tính tải hai lần.
- **Theo dõi từng dòng và giữ phiên bản chứng từ:** cho phép TA rời đi khi đã giải phóng hàng hợp lệ theo quy trình, trong khi kho vẫn chịu trách nhiệm phần chờ; người dùng tra được vì sao bảng kê cũ có ba kiện còn bản mới có một kiện.
- **Biên tải đích giảm:** nếu khả năng nhận thêm của TB giảm từ 45 xuống 30 kg trước khi thực hiện, không thể tiếp tục nguyên tập 38 kg. Chặn thực hiện theo phê duyệt cũ, đánh giá lại lựa chọn chuyến/phạm vi và phê duyệt thay đổi; không tự bỏ K03 mà vẫn báo DC-018 hoàn thành. Nếu đã dỡ thì kho tiếp tục nhận giữ cho đến khi có phương án mới đủ bằng chứng.

## 9. Ngoại lệ phải phân tích trước khi nghiệm thu

### 9.1. Quét trùng và gửi lại khi mất kết nối

Thiết bị gửi lại cùng một sự kiện xếp `K02` lên `TB` ba lần. Hệ thống chỉ ghi hiệu lực xếp một lần; tải thực xếp tăng 18 kg một lần và không tạo ba bàn giao. Các lần nhận trùng có thể được lưu phục vụ kiểm tra nhưng không tác động lặp.

Nếu nhân viên quét lại cùng kiện bằng một mã sự kiện mới, chỉ kiểm tra trùng mã sự kiện là chưa đủ. Cần xét ngữ cảnh: kiện đã ở `TB` và chưa có lần dỡ hợp lệ tiếp theo thì lần xếp lại này không tăng tải. Ngược lại, đã dỡ rồi xếp lại thật là một thao tác mới cần được ghi nhận.

Khi mất kết nối, màn hình phải phân biệt **đã lưu tại thiết bị** với **đã được hệ thống chấp nhận**. Trước khi xuất phát, tổ vận hành cần xử lý các dòng chưa đồng bộ hoặc thực hiện thủ tục ngoại lệ đã được phân quyền, thay vì hiểu màu xanh cục bộ là đã đối soát đủ.

### 9.2. Sự kiện đến sai thứ tự

Máy chủ nhận sự kiện “xếp TB” của `K03` trước sự kiện “dỡ TA”. Không nên áp trạng thái theo thứ tự nhận một cách mù quáng:

1. Giữ cả dữ liệu nhận được và dấu thời gian.
2. Đánh dấu chuỗi đang thiếu bước, chưa công nhận kiện cùng lúc thuộc hai xe.
3. Khi dữ liệu dỡ đến, kiểm tra yêu cầu chuyển, người giao nhận, vị trí và tính phù hợp của trình tự thực tế.
4. Chấp nhận chuỗi hợp lệ hoặc chuyển người phụ trách xác minh nếu vẫn mâu thuẫn.

Một sự kiện cũ đến muộn không được kéo kiện từ `TB` quay lại `TA` chỉ vì nó được xử lý sau cùng.

### 9.3. Hai điều phối viên cùng chuyển một kiện

Hai yêu cầu đồng thời muốn chuyển `K02` từ `TA` sang `TB` và `TC`. Hệ thống chỉ được chấp nhận một phân công chuyển đang hiệu lực. Yêu cầu còn lại phải nhận thông báo về tình trạng hiện tại để người điều phối xem lại, không tự ghi đè.

Việc kiểm tra phải có hiệu lực tại thời điểm chốt, không chỉ khi mở màn hình. Quy tắc tương tự áp dụng cho giữ chỗ tải: hai yêu cầu không được cùng sử dụng một phần tải còn trống như thể chưa có yêu cầu kia.

### 9.4. Chuyến nguồn đóng trong lúc đang chuyển

Nếu `TA` bị đóng bảng kê trong khi một số kiện của `DC-018` chưa rõ đã dỡ hay chưa, phải chặn việc chốt trái quy tắc hoặc yêu cầu xử lý ngoại lệ có thẩm quyền. Không cho cả thao tác đóng chuyến và thao tác chuyển cùng thành công trên hai phiên bản dữ liệu mâu thuẫn.

Điều kiện xuất phát cần được quy định rõ: bảng kê phản ánh đúng hàng trên xe, không còn mâu thuẫn vị trí, và các bàn giao bắt buộc đã được xác nhận. Phần hàng đang chờ chuyển đã được dỡ và bàn giao kho đầy đủ không nhất thiết phải giữ xe nguồn chờ đích xếp xong; quyết định này phụ thuộc quy trình và điều kiện dịch vụ.

### 9.5. Không tìm thấy kiện hoặc kiện sai điểm đến

Quét một mã không thuộc `DC-018` không được làm mã đó tự tham gia yêu cầu. Nhân viên cần được báo mã kỳ vọng hoặc lý do từ chối. Nếu thiếu `K03`, không cho xác nhận bằng nhập tay “đã đủ 2 kiện” mà không có cơ chế ngoại lệ và bằng chứng tương ứng.

Nếu không xác định được vị trí `K03`, giữ bằng chứng cuối cùng đã xác thực, tạo ngoại lệ tìm kiện và gắn người xử lý. Không dùng trạng thái “đã chuyển” để đóng công việc đang thiếu hàng.

### 9.6. Hủy hoặc đổi tiếp sang chuyến thứ ba

Nếu `TB` hỏng trước khi hàng được xếp, giải phóng giữ chỗ và điều chỉnh kế hoạch có lý do. Nếu hàng đã ở trên `TB`, phải có thao tác dỡ thực tế và yêu cầu tiếp theo cho chuyến `TC`. Chuỗi `TA → khu chờ → TB → khu chờ → TC` được giữ đầy đủ; không rút gọn lịch sử thành `TA → TC`.

### 9.7. Có chênh lệch tiền thu hộ

Bảng kê COD xuất hiện hai dòng cùng yêu cầu thu 1.200.000 đồng sau khi tách chuyến là dấu hiệu nhân đôi phân công thu, không phải tăng doanh thu. Cần đối chiếu nghĩa vụ gốc, phần đã giao, bằng chứng giao, giao dịch thu và bảng kê nộp tiền.

Nếu thực tế đã thu hoặc nộp sai số, chuyển sang quy trình đối soát tiền có người chịu trách nhiệm. Không sửa số thu thực tế để khớp bảng kê, không xóa lịch sử lần thu và không coi thao tác chuyển kiện là chứng từ bàn giao tiền.

## 10. Quy tắc nghiệm thu gắn với bằng chứng

Các tiêu chí dưới đây dùng dữ liệu của ví dụ. Khi triển khai cần gắn mỗi tiêu chí với vai trò, màn hình hoặc báo cáo quan sát được.

| Tình huống kiểm thử | Kết quả mong đợi và bằng chứng |
|---|---|
| Chuyển K02, K03 đúng quy trình | TA còn K01; TB có K02, K03; 3 mã kiện được bảo toàn; tra được dỡ, nhận, xếp và bản bảng kê trước/sau |
| K03 mới nằm B-03 | Yêu cầu chưa hoàn thành; kho là bên giữ K03; không ghi K03 thực xếp TB |
| Chuyển kiện mới dự kiến xếp TA | Có lịch sử đổi kế hoạch nhưng không có sự kiện dỡ TA giả |
| Quét K02 lặp hoặc gửi lại sự kiện | Không tăng số kiện, tải và bàn giao lần hai; người dùng thấy kết quả phù hợp |
| Xếp TB đến trước dữ liệu dỡ TA | Không tạo hai vị trí thực tế hợp lệ; có hàng chờ đối soát và cách giải quyết sau khi dữ liệu bổ sung đến |
| Quét kiện ngoài danh sách duyệt | Bị từ chối hoặc đưa vào luồng sửa phạm vi cần duyệt; không âm thầm thêm kiện |
| Hai yêu cầu cùng chọn K02 | Chỉ một yêu cầu có hiệu lực; yêu cầu còn lại thấy xung đột rõ ràng |
| TB chỉ còn khả năng nhận 30 kg | Không phê duyệt hoặc thực xếp cả tập 38 kg trái giới hạn; đề xuất thay đổi phải được xử lý thành phạm vi mới rõ ràng |
| TA đã xuất phát | Không chỉnh lùi bảng kê như hàng chưa đi; yêu cầu bàn giao tại điểm phù hợp hoặc xử lý sai lệch có bằng chứng |
| Hủy sau khi đã dỡ | Kiện vẫn ở vị trí và bên giữ đã nhận; có hành động xử lý tiếp, không tự quay về trạng thái trên TA |
| Tách chuyến của VD-81 | Không đánh dấu cả VD-81 đã giao, không phát sinh lần giao thất bại do chuyển trung chuyển |
| Kiểm tra COD | Nghĩa vụ vẫn 1.200.000 đồng một lần; không tự chia theo 12/18/20 kg, không nhân đôi khoản thu ở hai chuyến |
| Điều chỉnh nhầm rồi sửa lại | Có người sửa, lý do, bản ghi gốc và bản ghi điều chỉnh; không xóa dấu vết gốc |

Ngoài trạng thái cuối, cần kiểm tra cả **giai đoạn chuyển tiếp**. Rất nhiều lỗi chỉ lộ ra khi một kiện đã dỡ còn kiện kia chưa dỡ, hoặc khi dữ liệu chỉ đồng bộ được một phần.

## 11. Những câu hỏi BA cần chốt với vận hành

- Đơn vị nhỏ nhất được chuyển là kiện, bao hay pallet? Điều kiện nào cho phép mở đơn vị gom?
- Những loại dịch vụ nào buộc các kiện phải đi cùng? Ai có quyền cho phép tách và ai theo dõi nguy cơ trễ cam kết?
- Mốc nào là khóa bảng kê, mốc nào là xuất phát? Khi mở lại cần ai chấp thuận và phát hành lại chứng từ ra sao?
- Sự kiện nào chuyển trách nhiệm giữ hàng? Có cần hai bên xác nhận và xử lý từ chối nhận như thế nào?
- Khu chờ có mã vị trí bắt buộc không? Kiện quá hạn chờ được cảnh báo cho ai?
- Nếu thiết bị mất kết nối, điều kiện nào cho phép xe đi? Ai chịu trách nhiệm đối soát phần chưa đồng bộ?
- Một yêu cầu được hoàn thành từng phần hay phải toàn bộ? Khi đóng có ngoại lệ, phần còn lại được theo dõi ở hồ sơ nào?
- Khi đổi phương tiện hoặc tải đích, ai kiểm tra lại khả năng nhận thực tế?
- Khi giao từng phần, bằng chứng giao xác nhận những kiện nào? COD thu một lần hay được chia theo quy tắc đã duyệt?
- Ai được sửa sai quét, và ai kiểm tra sửa sai liên quan đến tiền hoặc bàn giao trách nhiệm?

Các câu trả lời cần được chuyển thành quy tắc quyết định và tiêu chí nghiệm thu cụ thể. “Linh hoạt cho vận hành” không đủ để xác định ai được làm gì khi có thiếu kiện hoặc lệch tiền.

## Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân và hệ quả thực tế | Cách sửa cụ thể |
|---|---|---|
| Sửa mã chuyến ở cấp vận đơn để chuyển K02/K03 | Nhầm vận đơn với tập kiện; K01 bị kéo sang TB dù thực tế ở TA | Chọn mã kiện, hiển thị M và R trước duyệt; kiểm tra TA vẫn chứa K01 |
| Duyệt là báo đã xếp TB | Gộp kế hoạch với thực tế; điều phối tưởng hàng đã rời nguồn | Tách dự kiến/giữ chỗ khỏi thực xếp; chỉ cập nhật thực xếp khi bằng chứng đã được chấp nhận |
| Dỡ TA nhưng không ghi bên nhận và vị trí chờ | Bỏ sót khoảng chuyển trách nhiệm, không ai chịu trách nhiệm khi thiếu kiện | Bắt buộc mã vị trí và xác nhận nhận giữ hoặc bàn giao trực tiếp; không đóng bước bàn giao khi thiếu bên nhận |
| Mỗi lần nhận lại sự kiện đều cộng tải | Chỉ đếm bản tin thay vì thao tác có hiệu lực; TB bị tăng tải và số kiện ảo | Nhận diện gửi lại và kiểm tra ngữ cảnh trạng thái kiện; xếp K02 lặp không cộng thêm 18 kg |
| Sự kiện cũ đến sau kéo kiện quay về TA | Dùng thứ tự nhận làm thứ tự nghiệp vụ; mất dấu chuỗi thực tế khi mất mạng | Giữ cả hai mốc thời gian, đối chiếu bằng chứng và quan hệ thao tác; sự kiện cũ chỉ bổ sung lịch sử, không ghi đè mù quáng |
| Hủy sau khi dỡ bằng cách phục hồi trạng thái trên TA | Coi hủy yêu cầu là đảo ngược vật lý; bảng kê báo có kiện nhưng xe không có | Giữ trạng thái tại khu chờ và bên giữ; tạo hành động xếp lại hoặc chuyển tiếp có bằng chứng mới |
| Sao chép COD 1.200.000 đồng thành hai khoản thu | Đồng nhất chuyến với nghĩa vụ thu hộ; có nguy cơ hai tuyến cùng thu đủ | Liên kết nghĩa vụ gốc duy nhất; phân biệt dòng tham chiếu và quyền thu, đối chiếu với POD, giao dịch thu và bảng kê nộp tiền |

## Bài thực hành

Các bài là những tình huống giả định độc lập, không cộng dồn tải hoặc COD giữa các bài. Với mỗi bài, đánh số đầu ra theo yêu cầu để tự đối chiếu đáp án.

### Bài 1. Chỉ đổi kế hoạch, chưa có thao tác dỡ

Đơn DH-91/VD-91 có P01 = 8 kg, P02 = 14 kg, P03 = 6 kg. Cả ba đang được kho giữ tại B-01 và mới có kế hoạch đi XA, chưa thực xếp. Yêu cầu DC-021 chuyển riêng P02 sang XB. XB còn nhận được 20 kg, đủ thể tích, phù hợp tuyến và các kiện được phép đi khác chuyến.

Yêu cầu đầu ra:
1. Liệt kê M, R và số kg kế hoạch của mỗi chuyến sau duyệt.
2. Tính tải giữ chỗ cho DC-021 và khả năng khối lượng XB còn lại sau giữ chỗ.
3. Ghi vị trí/bên giữ hiện tại và xác định có cần sự kiện dỡ XA không; nêu bằng chứng còn thiếu để hoàn thành chuyển.

### Bài 2. Nhật ký đến muộn và quét lại

DC-027 được duyệt chuyển K11 = 9 kg từ TA sang TB. K11 đã thực xếp TA; TB đang có 30 kg hàng khác và đủ tải nhận thêm K11. Không có nghiệp vụ dỡ TB sau khi xếp K11. Đồng hồ thiết bị đã được kiểm chứng; các bên và vị trí trong chứng cứ đều hợp lệ.

| Mã sự kiện | Thao tác thực tế | Giờ thao tác | Giờ hệ thống nhận |
|---|---|---|---|
| E41 | Dỡ K11 khỏi TA | 09:00 | 09:08 |
| E42 | Kho nhận K11 tại B-02, tham chiếu E41 | 09:01 | 09:08 |
| E43 | Xếp và nhận K11 lên TB | 09:04 | 09:06 |
| E43 gửi lại | Cùng dữ liệu của E43 | 09:04 | 09:09 |
| E44 | Quét xếp lại K11 lên TB, mã sự kiện mới | 09:05 | 09:09 |

Yêu cầu đầu ra:
1. Nêu cách xử lý lúc 09:06 và sau khi chuỗi E41/E42 được kiểm tra lúc 09:08.
2. Tính tải thực xếp TB sau đối soát đầy đủ; giải thích riêng tác động của E43 gửi lại và E44.
3. Liệt kê tối thiểu bốn dữ kiện cần giữ để giải thích kết quả khi có tranh chấp.

### Bài 3. Kiện cuối thiếu xác nhận trước khi đóng chuyến

Dùng tình huống DC-018: K02 đã lên TB. K03 có bằng chứng dỡ TA và kho nhận tại B-03, nhưng thiết bị xếp đích đang mất kết nối. Nhân viên nói đã xếp K03 lên TB; hệ thống chưa nhận sự kiện xếp. TB chuẩn bị đóng bảng kê. Chưa có xác nhận ngoại lệ được phê duyệt.

Yêu cầu đầu ra:
1. Tách điều được xác thực, lời báo hiện trường và điều chưa được công nhận; quyết định trạng thái DC-018.
2. Lập danh sách bằng chứng và điều kiện cần xử lý trước khi cho đóng chuyến; không giả định rằng lời báo đủ thay quét.
3. Nêu tác động tải nếu sự kiện xếp gửi lại hai lần, trong cả trường hợp chưa ghi hiệu lực và đã có xác nhận ngoại lệ hợp lệ.
4. Xác định nghĩa vụ COD và điều kiện thu theo giả định ở mục 8.

### Bài 4. Thiết kế nghiệm thu phần còn chờ và đối soát COD

DH-72/VD-72 có A1 = 10 kg, A2 = 15 kg, A3 = 5 kg, A4 = 10 kg, ban đầu đều thực xếp LA. DC-072 duyệt chuyển A2/A3 sang LB, LB còn khả năng nhận 25 kg và đủ các điều kiện khác. Ở mốc kiểm tra chuyển, A2 đã dỡ, bàn giao và lên LB đủ bằng chứng; A3 đã dỡ và kho nhận tại Z-02, chưa xếp LB. Điều kiện dịch vụ cho phép tách chuyến nhưng yêu cầu giao đủ bốn kiện rồi thu COD một lần 900.000 đồng. Bảng phân công COD đang có hai dòng cùng nhận quyền thu đủ 900.000 đồng, một cho mỗi tuyến.

Ở mốc giao nhận sau đó, độc lập với quyết định đóng chuyến ở mốc trên, cả bốn kiện đã được giao đủ với POD hợp lệ và biên lai xác nhận đã thu 900.000 đồng; bảng kê nộp tiền mới ghi nhận 800.000 đồng, không có khoản khấu trừ hay biên bản bổ sung đã được duyệt.

Yêu cầu đầu ra:
1. Lập ảnh chụp hàng/tải ở mốc kiểm tra chuyển, tính phần giữ chỗ DC-072 còn lại và quyết định có hoàn thành toàn bộ yêu cầu không.
2. Viết ít nhất ba tiêu chí Given–When–Then cho phần chờ, hoàn tất chuyển và ngăn nhân đôi quyền thu.
3. Đề xuất xử lý hai dòng phân công COD, rồi tính chênh lệch thu–nộp tại mốc giao nhận sau; chỉ rõ người xử lý và bằng chứng cần đối chiếu, không sửa số thực thu để ép khớp.

<details>
<summary>Đáp án gợi ý cho 4 bài thực hành</summary>

**Bài 1.**
1. M = {P02}, R = {P01, P03}; kế hoạch XA còn 14 kg, XB nhận kế hoạch 14 kg của P02. Tổng danh tính vẫn là ba kiện, tổng 28 kg; không gán cả VD-91 sang XB.
2. Giữ chỗ DC-021 là 14 kg; XB còn 20 − 14 = 6 kg theo giới hạn khối lượng đang xét. Đây không phải tải thực xếp và cũng không bảo đảm đủ thể tích cho kiện bất kỳ khác.
3. Cả ba kiện vẫn ở B-01 do kho giữ, chưa có thực xếp lên xe. Chỉ hủy phân công kế hoạch XA đối với P02, không sinh dỡ giả. Cần bàn giao và xác nhận xếp XB hợp lệ rồi đối soát phạm vi/chứng từ mới có thể hoàn thành.

**Bài 2.**
1. Lúc 09:06, tiếp nhận E43 ở diện chờ đối soát vì thiếu chuỗi rời nguồn và kho nhận; không công nhận hai vị trí thực tế cùng hiệu lực. Sau khi kiểm tra E41, E42 lúc 09:08, trình tự dỡ–nhận–xếp đã khớp với DC-027 nên có thể ghi hiệu lực chuỗi, giải phóng phần nguồn và chuyển trách nhiệm sang TB.
2. TB có 30 + 9 = 39 kg sau đối soát. E43 gửi lại không cộng thêm vì là cùng sự kiện. E44 cũng không cộng thêm vì K11 đã ở TB và không có dỡ TB xen giữa, dù mã sự kiện khác; cần giữ kết quả quét lại để giải thích cho người vận hành.
3. Giữ mã kiện/yêu cầu/chuyến, mã sự kiện và loại thao tác, hai mốc thời gian, vị trí, người thực hiện và bên giao/nhận, bằng chứng kèm theo, kết quả chấp nhận/trùng/chờ đối soát. Các dữ kiện này chứng minh cả trình tự vật lý và lý do không tăng tải lặp.

**Bài 3.**
1. Đã xác thực K03 rời TA và kho nhận tại B-03; đó là bằng chứng vị trí gần nhất, không bảo đảm kiện chắc chắn vẫn ở đó sau lời báo. Việc đã xếp TB mới là lời báo, chưa có hiệu lực xác nhận. DC-018 phải chờ đối soát, chưa hoàn thành toàn bộ; K02 vẫn giữ kết quả đã được công nhận.
2. Đối chiếu đúng mã K03 và DC-018, kiểm tra thực tế xe/khu chờ, người giao nhận, thời điểm thao tác, dữ liệu cục bộ chờ gửi và bằng chứng liên quan. Chỉ cho đóng chuyến sau khi bảng kê khớp hàng và các bàn giao bắt buộc được xác nhận, hoặc sau thủ tục ngoại lệ có thẩm quyền với chứng cứ được lưu theo quy trình; nếu chưa đạt thì chặn đóng. Không tự tạo POD hay thao tác xếp giả để vượt chặn.
3. Nếu chưa ghi hiệu lực xếp, một sự kiện hợp lệ làm tăng thực xếp TB thêm 20 kg; gửi lại không tăng lần hai. Nếu ngoại lệ đã ghi hiệu lực, liên kết dữ liệu đến muộn với cùng thao tác, không cộng thêm 20 kg nữa. Phần giữ chỗ được giải phóng tương ứng khi tải thực xếp được công nhận.
4. DH-81 vẫn chỉ có nghĩa vụ 1.200.000 đồng; phải giao đủ theo điều kiện tình huống mới thu một lần. Hai chuyến không có nghĩa hai khoản phải thu và quét xếp không phải bằng chứng giao người nhận.

**Bài 4.**
1. LA = {A1, A4}/20 kg; LB có A2/15 kg thuộc DC-072; Z-02 có A3/5 kg do kho giữ. Tổng bốn kiện vẫn 40 kg. Giữ chỗ DC-072 ban đầu 20 kg, còn 5 kg sau khi A2 được công nhận xếp; 15 kg thực xếp cộng 5 kg giữ chỗ nằm trong 25 kg năng lực ban đầu, không tính hai lần. DC-072 chưa hoàn thành vì A3 chưa xếp/đối soát đích.
2. Given A3 mới được kho nhận, When kiểm tra DC-072, Then hiển thị Z-02 và kho giữ, không ghi A3 ở LB và không hoàn thành toàn bộ. Given A3 đã lên LB đủ bằng chứng, When đối soát đủ tập {A2, A3}, Then hoàn tất DC-072, cập nhật bảng kê hai chuyến và giữ chỗ về 0. Given DH-72 có một nghĩa vụ thu 900.000 đồng, When tách chuyến, Then không cho hai phân công quyền thu đủ cùng hiệu lực; chỉ thu khi giao đủ theo quy tắc đã duyệt.
3. Đưa hai dòng quyền thu vào diện xung đột, giữ lịch sử và sửa phân công có thẩm quyền để chỉ còn quyền thu phù hợp một nghĩa vụ; các tuyến khác chỉ thấy thông tin tham chiếu, không có quyền thu thứ hai. Ở mốc giao nhận sau, chênh lệch thu–nộp là 900.000 − 800.000 = 100.000 đồng chưa đối soát, không phải bằng chứng chắc chắn mất tiền. Giao bộ phận đối soát COD phối hợp người thu và người nhận nộp kiểm tra POD bốn kiện, biên lai thu, bảng kê nộp, chứng từ bàn giao và xác nhận ngân quỹ/ngân hàng theo hình thức nộp. Giữ nguyên 900.000 thực thu và 800.000 đã ghi nhận nộp; chỉ bổ sung/điều chỉnh bằng chứng có lý do và thẩm quyền.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao đối chiếu đủ số lượng và tổng kg vẫn chưa chứng minh chuyển đúng kiện?
2. Một vận đơn có kiện đi hai chuyến có đồng nghĩa đã phát sinh hai lần giao đến người nhận không?
3. Khi kế hoạch đã đổi sang chuyến đích, vì sao vẫn cần hiển thị bên đang giữ tại kho?
4. Sau khi đã dỡ nguồn, vì sao nút hủy không được khôi phục trạng thái “đang trên nguồn” một cách tự động?
5. Thời điểm hệ thống nhận một lần quét khác gì thời điểm thao tác thực tế, và đâu là giới hạn của việc dựa vào đồng hồ thiết bị?
6. Vì sao bảng kê vận chuyển không thể thay thế POD, biên lai thu và bảng kê nộp COD?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. Có thể thiếu đúng một kiện và thừa một kiện khác cùng khối lượng. Phải kiểm tra tập mã M/R và quan hệ với danh sách được duyệt, không chỉ tổng cộng.
2. Không. Chuyến trung chuyển là hoạt động vận tải giữa các điểm; lần giao là lần thực hiện giao đến người nhận với kết quả và bằng chứng riêng. Tách chuyến không tự tạo lần giao hoặc kết quả giao.
3. Kế hoạch chỉ nói hàng dự kiến đi đâu, không nói ai đang chịu trách nhiệm vật lý. Bên giữ và vị trí kho giúp tìm hàng, xử lý quá hạn và xác định trách nhiệm nếu chưa xếp đích.
4. Hủy hồ sơ không đưa hàng trở lại xe. Cần giữ dấu vết dỡ/nhận và xác nhận hành động vật lý mới như xếp lại, giữ kho hoặc chuyển tiếp để bảng kê không báo hàng ảo.
5. Thời điểm thao tác mô tả sự kiện hiện trường, thời điểm nhận cho biết dữ liệu đến hệ thống khi nào; mất mạng có thể đảo thứ tự nhận. Đồng hồ thiết bị có thể lệch nên phải đối chiếu trình tự, yêu cầu chuyển và bằng chứng bàn giao, không chỉ sắp xếp theo một dấu thời gian.
6. Bảng kê vận chuyển chứng minh phạm vi hàng của chuyến, không tự chứng minh người nhận đã nhận hay tiền đã được thu/nộp. POD xác nhận phạm vi giao, biên lai ghi nhận thực thu, bảng kê/chứng từ nộp ghi nhận bàn giao tiền; phải liên kết chúng với nghĩa vụ gốc để phát hiện thiếu hoặc nhân đôi thu.

</details>

## Checklist nghiệm thu

- [ ] Xác định tập mã kiện được chuyển và tập ở lại; hợp hai tập bằng tập ban đầu và không có mã trùng giữa hai tập.
- [ ] Phân biệt được đơn, vận đơn, kiện, chuyến và lần giao trên màn hình truy vết; chuyển trung chuyển không sinh kết quả giao giả.
- [ ] Kiểm tra tuyến, tải, thể tích, điều kiện đi cùng và trạng thái đóng chuyến tại thời điểm chốt; có tái kiểm tra khi xe hoặc phạm vi thay đổi.
- [ ] Tách tải giữ chỗ khỏi tải thực xếp; mỗi kiện được công nhận lên đích giải phóng đúng phần giữ chỗ, không tăng hai lần.
- [ ] Kiện chưa từng xếp nguồn chỉ có lịch sử đổi kế hoạch, không có sự kiện dỡ nguồn giả.
- [ ] Mọi khoảng chờ sau khi dỡ có mã vị trí, bên giữ và bằng chứng nhận; xác định được người xử lý phần chờ quá hạn.
- [ ] Kiểm thử cả gửi lại cùng sự kiện và quét lại bằng mã mới; tải, số kiện và bàn giao không phát sinh lặp khi chưa có dỡ xen giữa.
- [ ] Với cập nhật sai thứ tự hoặc mất kết nối, hiển thị rõ phần chưa được chấp nhận, không công nhận hai vị trí cùng hiệu lực và có điều kiện giải quyết trước đóng chuyến.
- [ ] Hủy sau khi dỡ và chuyển tiếp sang chuyến thứ ba đều giữ nguyên lịch sử, có hành động mới thay vì sửa lùi trạng thái vật lý.
- [ ] Hoàn thành toàn bộ chỉ khi mọi dòng trong phạm vi hiện hành đã đủ bằng chứng; phần còn lại khi đóng ngoại lệ có vị trí, bên giữ và hồ sơ tiếp tục xử lý.
- [ ] Tra được bảng kê nguồn trước/sau, bảng kê đích và xác nhận các bên đã nhận bản điều chỉnh phù hợp với hàng thực tế.
- [ ] COD không bị nhân đôi khi tách chuyến; đối chiếu được nghĩa vụ gốc, POD theo kiện, biên lai thu và chứng từ nộp; mọi chênh lệch có người phụ trách và không bị che bằng sửa số thực thu.

## Kết luận

Chuyển một phần hàng an toàn về dữ liệu là bảo toàn được **danh tính kiện, vị trí thực tế, lịch sử chứng từ và chuỗi trách nhiệm** trong suốt khoảng giữa hai chuyến. Cách phân tích tốt không dừng ở trạng thái “đã chuyển”, mà chỉ ra bằng chứng cần có ở từng bước, cách đối soát khi dữ liệu đến trễ và cách xử lý phần chưa xong. Nhờ vậy, vận hành tìm được hàng, người giao nhận biết đúng phần mình giữ và bộ phận COD không phải suy đoán nghĩa vụ thu tiền từ một lần đổi chuyến.

## Tài liệu tham khảo

1. [GS1 — EPCIS và Core Business Vocabulary](https://www.gs1.org/standards/epcis): Tra mô hình sự kiện truy xuất và từ vựng nghiệp vụ để mô tả đối tượng, thời gian, vị trí và bước xử lý trong chuỗi bàn giao; không coi chuẩn này tự quy định quyền phê duyệt chuyển của doanh nghiệp.
2. [GS1 — Serial Shipping Container Code (SSCC)](https://www.gs1.org/standards/id-keys/sscc): Tra nguyên tắc nhận diện đơn vị logistics để phân biệt mã đơn vị gom với danh tính kiện thành viên khi tách và chuyển; không mặc định mọi mã kiện nội bộ đều là SSCC.
3. [UNECE — Bộ quy tắc thực hành đóng gói đơn vị vận tải hàng hóa (CTU Code), cổng Transport](https://unece.org/transport): Tìm CTU Code, đặc biệt chương về chuỗi trách nhiệm và kiểm tra khi đóng/xếp hàng, để đối chiếu vai trò, bàn giao và tính phù hợp của thao tác vật lý. Quy tắc trạng thái phần mềm và thu hộ trong bài vẫn cần được đơn vị vận hành xác nhận.
