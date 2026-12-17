# Kiểm tra giới hạn tải theo khối lượng, thể tích và điều kiện hàng

> **Trọng tâm bài học:** Kiểm tra đồng thời khối lượng, thể tích và điều kiện hàng cho đúng tập kiện trên từng xe/chặng, từ giữ chỗ đến xác nhận xuất phát. **Nguyên tắc cốt lõi:** Chỉ cho qua khi đủ bằng chứng cho mọi điều kiện bắt buộc; quét trùng, hủy phân công hay dữ liệu đến muộn không được tự làm tăng hoặc giải phóng năng lực thực tế.

## Mục tiêu học tập

- Phân biệt đơn hàng, kiện hàng, vận đơn và lần giao khi xác định đối tượng chiếm tải.
- Tính tải cam kết và phần năng lực còn lại theo khối lượng thực, thể tích ngoài bao gói và dự phòng đã xác nhận.
- Kiểm chứng khả năng qua cửa, chồng xếp, bảo quản và phân bố tải trước khi chấp nhận một phương án.
- Thiết kế quy tắc giữ chỗ, xác nhận xếp/dỡ và chặn đóng chuyến không đếm trùng kiện.
- Xử lý quét lặp, cập nhật sai thứ tự và mất kết nối bằng nhật ký có truy vết trách nhiệm.
- Viết tiêu chí nghiệm thu cho xếp một phần và bàn giao thông tin kiện/COD sang khâu giao nhận mà không suy diễn tiền từ tải xe.

Một chuyến xe có thể còn chỗ trống nhưng đã hết tải khối lượng. Ngược lại, xe có thể còn tải trọng nhưng không còn không gian đặt một kiện cồng kềnh. Cũng có trường hợp cả hai chỉ số đều đạt nhưng hàng không phù hợp với điều kiện bảo quản, cửa thùng hoặc cách chồng xếp. Vì vậy, kiểm tra tải không phải một phép so sánh duy nhất mà là tập điều kiện phải đồng thời thỏa mãn trước khi nhận thêm hàng và trước khi cho xe rời điểm xuất phát.

Trong nghiệp vụ logistics, BA cần làm rõ **đang kiểm tra đối tượng nào, dùng số liệu nào, kiểm tra ở bước nào và ai có quyền xử lý khi không đạt**. Bài này tập trung vào hàng hóa thông thường, hợp lệ; các con số là dữ liệu học tập, không thay thế thông số phương tiện, giới hạn pháp lý hay hướng dẫn xếp tải đã được xác nhận tại đơn vị vận hành.

## 1. Xác định đúng đơn vị kiểm tra và phạm vi trách nhiệm

### Không kiểm tra tải bằng số lượng đơn hàng

| Đối tượng | Ý nghĩa trong kiểm tra tải |
|---|---|
| Đơn hàng | Yêu cầu thương mại; một đơn có thể được đóng thành nhiều kiện và đi trên nhiều chuyến theo thỏa thuận |
| Kiện hàng | Đơn vị vật lý cần nhận diện, cân đo và xác nhận lên/xuống xe; có thể cần quản lý quan hệ kiện con với pallet |
| Vận đơn | Hồ sơ vận chuyển gắn các kiện với dịch vụ, tuyến và trách nhiệm; không mặc định một vận đơn chỉ có một kiện |
| Chuyến/chặng vận chuyển | Phạm vi sử dụng năng lực của phương tiện trong một đoạn hành trình cụ thể |
| Lần giao | Một lần thực hiện giao cho người nhận; không phát sinh chỉ vì kiện được xếp lên xe trung chuyển |

Ví dụ, đơn DH-301 có ba kiện K-301-1, K-301-2 và K-301-3. Nếu mới xếp hai kiện thì tải xe chỉ tăng bằng khối lượng và thể tích của hai kiện đó. Không được nhân bản tải cả đơn qua mỗi lần quét, cũng không đánh dấu toàn bộ vận đơn đã lên xe. Phần còn lại phải có vị trí và phương án xử lý rõ ràng.

Nếu một pallet có mười kiện con, hệ thống phải quy định quét pallet xác nhận những kiện con nào. Không cộng đồng thời toàn bộ pallet và toàn bộ kiện con vào tổng tải. Khối lượng pallet, vật tư chèn lót và dụng cụ cố định phải được tính đúng một lần theo phương pháp đã chọn.

### Kiểm tra theo chặng có hàng trên xe

Với tuyến nhiều điểm, tải thay đổi khi giao xuống hoặc nhận thêm hàng. Cần kiểm tra từng trạng thái sau thao tác xếp/dỡ tại mỗi điểm, không chỉ tổng số hàng đã từng được phân công cho chuyến. Một kiện đã dỡ có xác nhận không còn chiếm tải của chặng kế tiếp; một kiện chỉ được dự kiến sẽ dỡ vẫn đang chiếm tải hiện tại.

Trách nhiệm kiểm tra nên được phân biệt:

- **Điều phối:** chọn xe, chặng, thứ tự điểm dừng và phương án gom hàng.
- **Kho:** xác nhận kiện thực tế, số đo, vị trí xếp và việc đưa hàng lên/xuống.
- **Người phụ trách phương tiện:** xác nhận cấu hình xe, tình trạng thùng và các điều kiện an toàn thuộc phạm vi được giao.
- **Giám sát có thẩm quyền:** xử lý dữ liệu thiếu, sai lệch, đổi xe hoặc chia lại tải. Quyền này không đồng nghĩa được bỏ qua giới hạn bắt buộc.

BA cần chỉ rõ ai chốt cho xe xuất phát và bằng chứng nào phải có trước khi người đó chốt.

## 2. Ba nhóm điều kiện phải cùng đạt

### 2.1. Khối lượng: phân biệt hàng, phương tiện và khối lượng tính cước

Khối lượng hàng thực chở bao gồm hàng và phần bao bì/vật tư đi cùng theo quy ước cân. Khối lượng toàn bộ phương tiện khi vận hành còn gồm xe, nhiên liệu, người và các trang bị khác. Không dùng nhãn “xe 2 tấn” làm dữ liệu duy nhất nếu chưa xác định nó chỉ giới hạn nào.

Một cách mô tả giới hạn nghiệp vụ:

```text
M_cho_phep = nhỏ nhất trong các giới hạn có hiệu lực cho xe/chặng:
  - khối lượng hàng xe được phép chở;
  - giới hạn hàng suy ra từ khối lượng toàn bộ cho phép
    trừ khối lượng xe sẵn sàng chạy thực tế;
  - giới hạn tuyến/điểm tiếp nhận đã được xác nhận;
  - giới hạn vận hành bắt buộc khác, nếu áp dụng.

M_ke_hoach = M_cho_phep - du_phong_khoi_luong
```

Danh sách trên phải được đơn vị vận hành xác nhận theo phạm vi thực tế; phép tính không tự chứng minh rằng phương tiện phù hợp pháp lý. Giới hạn tải trục, tải sàn hoặc tải tập trung là những điều kiện riêng, không được coi là đã đạt chỉ vì tổng khối lượng đạt.

Phần dự phòng là chính sách nội bộ có lý do rõ ràng, chẳng hạn dành cho vật tư chưa cân riêng. Không trừ hai lần cùng một phần dự phòng. Không dùng “dung sai cân” như quyền được chở vượt giới hạn bắt buộc.

**Khối lượng quy đổi tính cước không phải khối lượng thực chở.** Một kiện nhẹ, cồng kềnh có thể bị tính cước theo thể tích, nhưng khi kiểm tra giới hạn khối lượng xe vẫn dùng khối lượng vật lý phù hợp. Thể tích được kiểm tra ở điều kiện khác.

### 2.2. Thể tích: tổng thể tích chỉ là điều kiện cần

Với kiện hộp chữ nhật, kích thước ngoài đã đóng gói:

```text
v_kiện (m³) = dài (m) × rộng (m) × cao (m)
Nếu số đo là cm: v_kiện (m³) = dài × rộng × cao / 1.000.000
```

Cần phân biệt:

- **Thể tích hình học của thùng xe:** suy ra từ kích thước bên trong.
- **Thể tích được phép sử dụng:** đã xét phần không thể dùng, khu vực cần chừa và chính sách vận hành được phê duyệt.
- **Thể tích bao ngoài của hàng:** số đo kiện/pallet sau đóng gói, không phải thể tích sản phẩm bên trong.

Nếu thể tích sử dụng đã trừ lối thao tác và phần chừa vận hành thì không tiếp tục trừ lại cùng phần đó khi tính tải. Với hàng hình dạng bất quy tắc, cần phương pháp đo đã thống nhất và dấu hiệu nhận biết số đo ước lượng.

Ngay cả khi `tổng thể tích ≤ thể tích sử dụng`, vẫn cần kiểm tra khả năng bố trí:

- Kiện có qua cửa thùng và đặt vào vị trí dự kiến được không?
- Có cho phép xoay hoặc đặt nghiêng không?
- Có được chồng không, tối đa bao nhiêu lớp hoặc chịu được tải đè nào?
- Có chiếm một mặt sàn riêng dù phía trên còn trống không?
- Có giữ được lối thao tác, điểm chằng buộc và khả năng lấy hàng theo thứ tự dỡ không?

Một tỷ lệ lấp đầy thể tích thấp không tự chứng minh xếp tải kém. Hàng không được chồng hoặc hàng dễ vỡ có thể làm xe hết diện tích sàn trước khi hết m³.

### 2.3. Điều kiện hàng và phương tiện

Điều kiện hàng phải đến từ hồ sơ dịch vụ, quy cách đóng gói hoặc hướng dẫn đã được xác nhận, không suy đoán chỉ từ tên mặt hàng.

| Điều kiện | Câu hỏi BA cần chốt | Kết quả nếu không đáp ứng |
|---|---|---|
| Nhiệt độ/bảo quản | Dải yêu cầu là gì? Xe hoặc khoang nào đáp ứng? Cần bằng chứng kiểm tra nào? | Không nhận lên xe không phù hợp |
| Hướng đặt | Mặt nào phải hướng lên? Có được đổi hướng khi qua cửa không? | Chọn vị trí/xe khác nếu không thể giữ đúng |
| Chồng xếp | Có được chồng, giới hạn lớp hoặc tải đè ra sao? | Để riêng diện tích sàn hoặc đổi phương án |
| Đóng gói và độ nguyên vẹn | Có rách, móp, rò rỉ hoặc thiếu cố định không? | Giữ tại khu xử lý, không coi là hàng sẵn sàng xếp |
| Tương thích | Các nhóm hàng có được chung khoang, có cần ngăn cách không? | Tách khoang/chuyến theo quy tắc đã xác nhận |
| Phân bố tải | Vị trí đặt có phù hợp tải sàn, tải trục, cân bằng và phương án cố định không? | Điều chỉnh bố trí; không chỉ giảm tổng số kiện tùy tiện |
| Khả năng xếp/dỡ | Thiết bị tại cả điểm đi và điểm đến có phù hợp với kiện không? | Đổi phương án trước khi xuất phát |

Các điều kiện như “hàng dễ vỡ” phải chuyển thành thuộc tính có thể kiểm tra. Một ghi chú tự do có thể bổ sung bối cảnh, nhưng không đủ thay thế giới hạn chồng xếp hoặc yêu cầu bố trí cụ thể.

## 3. Dữ liệu tối thiểu và cách tính không đếm trùng

### Hồ sơ phục vụ một quyết định xếp tải

| Nhóm | Dữ liệu cần có |
|---|---|
| Xe/chặng | Mã xe, cấu hình thùng/khoang, chặng hiệu lực, giới hạn khối lượng, thể tích sử dụng, kích thước cửa và các hạn chế áp dụng |
| Kiện/đơn vị xếp | Mã kiện, quan hệ pallet–kiện con nếu có, khối lượng, kích thước ngoài, đơn vị đo, điều kiện bảo quản/chồng xếp, tình trạng bao bì |
| Nguồn số liệu | Cân/đo ở đâu, khi nào, ai hoặc thiết bị nào ghi nhận, mức độ xác nhận, phiên bản dữ liệu |
| Phân công tải | Kiện thuộc chuyến/chặng nào, đang giữ chỗ hay đã xếp, thời hạn giữ chỗ, vị trí xếp nếu quy trình yêu cầu |
| Dấu vết quyết định | Tổng tải trước/sau, giới hạn dùng để kiểm tra, kết quả từng điều kiện, mã lý do và người xử lý |

Không biến khối lượng hoặc kích thước thiếu thành `0`. Cũng không mặc định kiện chưa có điều kiện bảo quản là “không có yêu cầu”. Quy trình phải có nhánh yêu cầu bổ sung hoặc xác minh trước khi cam kết xếp tải.

### Giữ chỗ khác với đã xếp

Giả sử mỗi kiện chỉ có một trạng thái chiếm năng lực trên cùng chặng:

```text
CHUA_PHAN_CONG -> GIU_CHO -> DA_XEP
                       \-> HUY_GIU_CHO
DA_XEP -> DA_DO_XAC_NHAN
```

Đây là trạng thái phân công/xếp tải, không phải toàn bộ trạng thái vận chuyển của vận đơn.

Khi đánh giá nhận thêm hàng, cần tính cả năng lực đã cam kết:

```text
M_cam_ket = tổng M của kiện DA_XEP
          + tổng M của kiện GIU_CHO còn hiệu lực
V_cam_ket = tổng V của kiện DA_XEP
          + tổng V của kiện GIU_CHO còn hiệu lực

M_sau_de_xuat = M_cam_ket + M của các kiện đề xuất chưa được tính
V_sau_de_xuat = V_cam_ket + V của các kiện đề xuất chưa được tính
```

Hai tập `DA_XEP` và `GIU_CHO` không được giao nhau. Chuyển một kiện từ giữ chỗ sang đã xếp là chuyển trạng thái, **không cộng thêm lần thứ hai**. Kiện đã có trên chuyến không được xuất hiện lại trong tập đề xuất tăng tải.

Khi có cân xe thực tế, phải quy định cách đối chiếu với tổng cân kiện và phần vật tư. Không cộng số cân xe với tổng cân kiện như hai lô hàng độc lập. Mục đích là phát hiện chênh lệch, xác minh nguồn dữ liệu và quyết định có được xuất phát hay không.

## 4. Các điểm kiểm soát trong luồng gom chuyến và xếp tải

Sơ đồ dưới đây thể hiện các cổng quyết định nghiệp vụ. Nhánh “chưa đủ cơ sở” phải quay lại bổ sung bằng chứng, không dùng quyền giám sát để bỏ qua giới hạn bắt buộc. Khi kiểm tra lại, những kiện đã giữ chỗ/đã xếp vẫn chỉ chiếm năng lực một lần, không được cộng lại như đề xuất mới.

```mermaid
flowchart TD
    A["Chọn xe, chặng và tập mã kiện"] --> B["Nạp giới hạn, số đo và điều kiện có hiệu lực"]
    B --> C{"Dữ liệu và bằng chứng đã đủ?"}
    C -->|Chưa| D["Giữ tại khu chờ và yêu cầu xác minh"]
    D --> B
    C -->|Đủ| E{"Đạt kg, m³ và điều kiện bố trí?"}
    E -->|Không| F["Đổi xe, tách lô được phép hoặc điều chỉnh bố trí"]
    F --> A
    E -->|Có| G["Giữ chỗ trên tổng năng lực nhất quán"]
    G --> H["Quét kiện và xác nhận xếp đúng xe"]
    H --> I["Đối soát quét, hàng vật lý và sự kiện ngoại tuyến"]
    I --> J{"Tải và mọi xác nhận cuối đã đạt?"}
    J -->|Chưa| D
    J -->|Đạt| K["Chốt bảng kê và cho phép xuất phát"]
```

### Bước 1: Chọn xe và tập kiện dự kiến

Điều phối chọn xe/chặng và danh sách mã kiện cụ thể. Hệ thống lấy đúng phiên bản giới hạn có hiệu lực và chuẩn hóa đơn vị đo trước khi so sánh. Đổi xe hoặc đổi tuyến có thể thay đổi toàn bộ kết quả kiểm tra, nên phải đánh giá lại chứ không chỉ thay biển số trên bảng kê.

### Bước 2: Kiểm tra trước khi giữ chỗ

Kiểm tra đồng thời khối lượng, thể tích và các điều kiện áp dụng. Phân biệt ba kết quả:

- **Đạt:** có đủ dữ liệu, chưa vi phạm điều kiện nào.
- **Không đạt:** đã có bằng chứng vi phạm, ví dụ vượt giới hạn khối lượng hoặc xe không đáp ứng bảo quản.
- **Chưa đủ cơ sở:** thiếu số đo hoặc chưa xác nhận khả năng bố trí. Không hiển thị như “đạt có cảnh báo” nếu quy trình chưa cho phép giữ chỗ ở trạng thái này.

Nếu nhiều nhóm cùng giữ chỗ, quyết định phải dựa trên một tổng năng lực được cập nhật nhất quán. Không để hai người cùng đọc “còn 100 kg”, mỗi người thêm 80 kg và cả hai đều được chấp nhận.

### Bước 3: Quét và kiểm tra tại vị trí xếp

Nhân viên quét kiện, xác nhận đúng xe/chặng, đối chiếu bao bì và số đo có thay đổi hay không. Kiện được đóng lại làm tăng kích thước hoặc khối lượng phải được đánh giá lại. Nếu kiện chưa có giữ chỗ, cần kiểm tra năng lực trước khi xác nhận đã xếp.

Khi kết quả hệ thống không khớp hàng thực tế, người vận hành cần nhận một chỉ dẫn rõ ràng: dừng xếp, để kiện ở vị trí chờ nào, yêu cầu ai xác minh. Một thông báo “không hợp lệ” không đủ để vận hành an toàn.

### Bước 4: Đối soát trước khi đóng chuyến

Đối chiếu tối thiểu danh sách giữ chỗ, danh sách quét đã xếp và hàng vật lý. Xử lý kiện đã giữ chỗ nhưng chưa xếp, kiện xếp nhầm xe và các bản ghi còn chờ đồng bộ. Xác nhận bố trí, phân bố tải và điều kiện khoang theo trách nhiệm được giao.

Cho xuất phát chỉ khi dữ liệu và kiểm tra thực tế đáp ứng chính sách đóng chuyến. Nếu phát hiện quá tải, lựa chọn hợp lệ là dỡ bớt có xác nhận, đổi xe, chia chuyến hoặc sửa dữ liệu sai bằng bằng chứng. Không sửa giảm cân nặng của kiện chỉ để tổng tải chuyển sang màu xanh.

### Bước 5: Quản lý thay đổi sau khi đã kiểm tra

Hủy đơn hàng trên hệ thống không làm hàng đang nằm trên xe biến mất. Chỉ giải phóng năng lực đã xếp khi có xác nhận dỡ thực tế theo quy trình. Tương tự, nếu kiện chuyển sang xe khác, phải kết thúc trách nhiệm ở xe cũ và xác nhận ở xe mới, tránh cùng một kiện chiếm hai xe hoặc không thuộc xe nào.

Mỗi lần nhận thêm/dỡ xuống tại điểm trung gian đều cần áp dụng lại kiểm tra cho chặng tiếp theo. Chuyến đã đạt ở đầu tuyến không mặc nhiên đạt cho mọi thao tác bổ sung sau đó.

## 5. Sản phẩm mẫu: kiểm tra và chốt tải chuyến CT-048

### Dữ kiện học tập

Chuyến CT-048 dùng xe thùng thường, không có khả năng duy trì nhiệt độ lạnh. Giới hạn khối lượng hàng đã được xác nhận cho chặng là **2.000 kg**. Chính sách lập tải dành dự phòng **200 kg**, nên ngưỡng kế hoạch đang áp dụng là **1.800 kg**. Thể tích sử dụng đã xác nhận là **12,0 m³**, đã bao gồm các phần chừa theo chính sách, không trừ thêm lần nữa. Cửa thùng có bề rộng thông thủy **1,90 m**.

Các khối lượng dưới đây đã gồm bao bì và vật tư phân bổ; không có khối lượng pallet ngoài bảng cần cộng thêm. Thể tích là số đo ngoài bao gói. Tất cả nhóm chỉ áp dụng cho cùng một chặng, chưa có dỡ giữa đường.

| Nhóm | Số kiện | Tổng kg | Tổng m³ | Điều kiện liên quan |
|---|---:|---:|---:|---|
| Hàng đã xếp | 4 | 400 | 2,0 | Đã xác nhận phù hợp |
| A | 6 | 540 | 3,6 | Hàng thường, phương án bố trí đã được xác nhận |
| B | 8 | 700 | 4,8 | Hàng thường, phương án bố trí cùng A đã được xác nhận |
| C | 2 | 120 | 2,0 | Yêu cầu 2–8 °C theo hợp đồng minh họa |
| D | 1 | 80 | 0,8 | Kiện cứng 2,00 × 2,00 × 0,20 m; bắt buộc giữ đáy nằm ngang |

Nếu nhận tất cả:

```text
M = 400 + 540 + 700 + 120 + 80 = 1.840 kg
V = 2,0 + 3,6 + 4,8 + 2,0 + 0,8 = 13,2 m³
```

Phương án vượt ngưỡng kế hoạch **40 kg**, vượt thể tích sử dụng **1,2 m³**. Ngoài ra, C không phù hợp xe thường. Với hướng đặt đã ràng buộc, D cần bề rộng ít nhất 2,00 m khi qua cửa, lớn hơn 1,90 m; không được tự ý đặt nghiêng để ép qua cửa. Giảm tổng kg không giải quyết được hai lỗi điều kiện này.

Sau khi loại C và D khỏi phương án, chỉ nhận A và B:

```text
Số kiện sau xếp = 4 + 6 + 8 = 18 kiện
M = 400 + 540 + 700 = 1.640 kg
V = 2,0 + 3,6 + 4,8 = 10,4 m³

Còn theo ngưỡng kế hoạch: 1.800 - 1.640 = 160 kg
Còn thể tích sử dụng:    12,0 - 10,4 = 1,6 m³
```

Phương án A+B đạt theo dữ kiện bố trí đã được xác nhận. C và D vẫn phải được giao vị trí chờ và phương án vận chuyển khác; không được đánh dấu đã xếp hoặc để mất dấu trên bảng kê. Khoảng cách từ 1.640 kg đến giới hạn 2.000 kg không phải toàn bộ năng lực được tự do nhận thêm, vì chính sách hiện hành vẫn giữ dự phòng 200 kg.

Nếu sau đó có nhóm E gồm ba kiện, mỗi kiện **60 kg và 0,45 m³**, nhận cả E sẽ làm tổng thành **1.820 kg và 11,75 m³**. Thể tích đạt nhưng khối lượng không đạt ngưỡng kế hoạch. Không được lấy “còn m³” làm lý do chấp nhận.

Chỉ khi hợp đồng cho phép tách lô và có phương án hợp lệ cho kiện còn lại, điều phối mới xem xét nhận hai kiện E: tổng mới là **1.760 kg và 11,3 m³**. Vẫn phải xác nhận chỗ đặt, điều kiện hàng và danh sách hai mã kiện cụ thể trước khi giữ chỗ. Việc này không có nghĩa cả đơn hoặc cả vận đơn của E đã lên xe.

### Bộ đầu ra hoàn chỉnh cho phương án cơ sở A+B

Phần này chốt nhánh cơ sở chỉ nhận A+B; nhánh E ở trên là đề xuất bổ sung độc lập, chưa nằm trong bảng kê cơ sở. Để truy vết, bốn kiện đã xếp có mã HT-01, HT-02, HT-03, HT-04; nhóm A gồm A-1, A-2, A-3, A-4, A-5, A-6; nhóm B gồm B-1, B-2, B-3, B-4, B-5, B-6, B-7, B-8; nhóm C gồm C-1, C-2; nhóm D gồm D-1. Không suy ra các kiện trong một nhóm có cùng cân nặng nếu chỉ biết tổng nhóm.

| Mốc kiểm soát | Tải cam kết | Tải thực đã xếp | Đầu ra và trách nhiệm |
|---|---|---|---|
| Nhận đề xuất A+B+C+D | 400 kg; 2,0 m³ trước đề xuất | 4 kiện; 400 kg; 2,0 m³ | Điều phối lưu kết quả đề xuất không đạt; chưa cấp thêm chỗ cho tập đề xuất này |
| Chốt phương án A+B | 1.640 kg; 10,4 m³ | Vẫn 4 kiện; 400 kg; 2,0 m³ | Giữ chỗ 14 mã A/B: 1.240 kg; 8,4 m³. C-1, C-2 chuyển khu chờ xe phù hợp bảo quản; D-1 chờ xe có cửa phù hợp |
| Kho xác nhận đủ 14 kiện A/B lên đúng CT-048 | Vẫn 1.640 kg; 10,4 m³ | 18 kiện; 1.640 kg; 10,4 m³ | Chuyển giữ chỗ thành đã xếp, không cộng lại tải cam kết; nhật ký ghi mã kiện, xe/chặng, sự kiện, người/thiết bị và phiên bản phân công |
| Đối soát trước đóng chuyến | 1.640 kg; 10,4 m³ | Cùng 18 mã trên xe và trên bảng kê | Kho xác nhận bao bì, vị trí, điều kiện bố trí; người phụ trách phương tiện xác nhận các kiểm tra được giao; không còn sự kiện xếp/dỡ chưa xử lý |
| Chốt xuất phát nhánh cơ sở | 1.640 kg; 10,4 m³, còn 160 kg; 1,6 m³ theo kế hoạch | Không thay đổi | Người có quyền chốt lưu bảng kê cuối, phiên bản giới hạn, bằng chứng xác nhận và các kiện C/D đang chờ; không ghi C/D đã xếp |

Bảng kê cuối gồm đúng 18 mã đã nêu ở hàng đã xếp và nhóm A/B; danh sách giữ chỗ còn hiệu lực bằng rỗng. Hồ sơ theo dõi C/D có vị trí chờ, người phụ trách và yêu cầu lập phương án khác, chưa phải cam kết rằng đã tìm được xe mới. Việc xuất phát vẫn phụ thuộc xác nhận thực địa, không chỉ bảng tổng tải.

| Quy tắc | Điều kiện và kết quả nghiệp vụ | Bằng chứng cần lưu |
|---|---|---|
| R1 — Chấp nhận tập kiện | Chỉ giữ chỗ khi sau thêm không vượt 1.800 kg, 12,0 m³ và mọi điều kiện liên quan đều đạt; thiếu dữ liệu chuyển xác minh | Tập mã kiện, tổng trước/sau, giới hạn và phiên bản số đo |
| R2 — Chặn C/D | C không đi xe thường; D không qua cửa 1,90 m theo hướng bắt buộc. Không cho phép “bù” bằng phần kg còn dư | Mã điều kiện không đạt và người nhận xử lý tại khu chờ |
| R3 — Quét xác nhận | Một kiện chuyển từ giữ chỗ sang đã xếp chỉ một lần; quét lại trả “đã ghi nhận”, tải cam kết không đổi | Mã sự kiện, mã kiện, xe/chặng, trạng thái trước/sau |
| R4 — Cho xuất phát | Danh sách vật lý khớp bảng kê, tải/điều kiện đạt, giữ chỗ dư đã giải quyết và không còn sự kiện chưa đối soát | Bảng kê phiên bản cuối và xác nhận theo vai trò |
| R5 — Thêm lô E | Cả ba E không đạt 1.800 kg; chỉ hai mã được xét nếu cho phép tách lô và bố trí được. Bổ sung sau chốt phải mở lại kiểm tra, không sửa ngầm bảng kê | Hai mã được nhận, kiện còn lại, lý do và phiên bản bảng kê mới |

**Bốn điểm phân tích thiết kế:**

1. **Tách tải cam kết khỏi tải thực đã xếp:** ngăn điều phối cấp lại 1.240 kg đang giữ cho A/B, nhưng vẫn cho kho thấy 14 kiện chưa thực sự lên xe.
2. **Đánh giá theo mã kiện và xe/chặng:** cho phép tách lô có kiểm soát; một vận đơn nhiều kiện không bị nâng trạng thái toàn bộ vì một lần quét.
3. **Giữ các cổng điều kiện độc lập:** C/D không thể được nhận bằng cách giảm khối lượng của nhóm khác, vì vấn đề là bảo quản/cửa thùng.
4. **Chốt bằng phiên bản và bằng chứng:** đổi xe, cân lại hoặc thêm E làm thay đổi đầu vào; phải đánh giá và phê duyệt lại thay vì tái sử dụng dấu “đạt” cũ.

**Nhánh ngoại lệ có đầu-cuối:** Sau khi A/B đã xếp đủ, thiết bị gửi lại sự kiện xếp A-1. Given bảng kê đã có A-1 trong 18 mã, When nhận lại cùng mã sự kiện hoặc nhận mã sự kiện mới nhưng vẫn cùng nghiệp vụ xếp trên CT-048, Then phản hồi đã ghi nhận, giữ 18 kiện và 1.640 kg/10,4 m³, lưu dấu vết kiểm tra trùng. Nếu sự kiện lại chỉ sang xe khác khi chưa có dỡ ở CT-048 thì ghi xung đột trách nhiệm, yêu cầu kho xác minh và chặn chốt chuyến liên quan cho đến khi đối soát; không chuyển xe chỉ theo thời điểm nhận dữ liệu.

## 6. Quy tắc cho ngoại lệ và chất lượng nhật ký quét

### Quét trùng

Quét lại cùng kiện trên cùng xe/chặng phải trả về trạng thái đã ghi nhận, không tăng tải và không tạo thêm một lần bàn giao vật lý. Có thể lưu sự kiện quét để truy vết nhưng sự kiện đó không đồng nghĩa một đơn vị hàng mới.

Nên phân biệt trùng mã sự kiện do thiết bị gửi lại với hai sự kiện khác mã nhưng cùng xác nhận một kiện đã xếp. Cả hai đều không được làm thay đổi tổng tải lần thứ hai. Nếu cùng mã kiện xuất hiện ở xe khác trong khi chưa dỡ khỏi xe cũ, phải báo xung đột phân công thay vì tự coi lần quét mới nhất là đúng.

### Cập nhật sai thứ tự

Sự kiện “đã xếp” có thể về máy chủ sau yêu cầu “hủy giữ chỗ” vì đường truyền chậm. Không chỉ sắp theo giờ nhận rồi áp dụng tất cả. Cần đối chiếu phiên bản phân công, mốc thực hiện, mã thiết bị và trạng thái vật lý đã xác nhận.

Ví dụ, hủy giữ chỗ xảy ra khi kiện đã ở trên xe nhưng chưa đồng bộ: không được giải phóng tải chỉ từ lệnh hủy. Hồ sơ phải vào nhánh cần đối soát, giữ trách nhiệm của chuyến cho đến khi xác minh đã dỡ hoặc chấp nhận kiện theo phương án còn hiệu lực. Nếu phát sinh vượt ngưỡng, không cho đóng chuyến trước khi xử lý.

### Mất kết nối

Thiết bị có thể lưu lần quét cục bộ, nhưng “đã lưu trên thiết bị” khác với “đã được hệ thống chấp nhận xếp”. Phương án bảo thủ là chỉ thao tác trong danh sách năng lực đã được giữ chỗ trước và không cho thiết bị tự cấp thêm năng lực từ một con số có thể đã cũ.

Phải chốt cách xử lý thời hạn giữ chỗ khi thiết bị mất mạng. Nếu hàng có thể đã lên xe, không tự nhả năng lực chỉ vì hết hạn rồi cấp chỗ đó cho kiện khác. Những giữ chỗ này cần được đối soát hoặc khóa chờ xác minh. Trước đóng chuyến, các thiết bị tham gia phải đồng bộ/đối soát theo quy định; phần chưa rõ không được âm thầm coi là không có hàng.

### Đo lại và sai lệch cân

Lưu cả số đo cũ, số đo mới, nguồn và người xác nhận; cập nhật kế hoạch theo số liệu được chấp thuận mà không xóa dấu vết. Nếu dùng khoảng bất định để kiểm tra bảo thủ thì phải quy định công thức và mức áp dụng.

Ví dụ, tổng đã đo là 1.792 kg, với phần bất định tăng thêm được quy định là 12 kg, thì giá trị kiểm tra bảo thủ là **1.804 kg**, không đạt ngưỡng kế hoạch 1.800 kg. Đây không phải bằng chứng đã vượt giới hạn khối lượng hàng 2.000 kg. Hành động phù hợp là xác minh lại, điều chỉnh phương án hoặc xử lý dự phòng theo thẩm quyền; không kết luận chung chung là “xe quá tải pháp lý”.

### Giao một phần và thu hộ COD

Việc cho phép xếp một phần chỉ quyết định kiện nào đi chuyến này, không xác nhận người nhận đã nhận hàng và không xác nhận tiền đã thu. Khi giao một phần ở đầu cuối, cần liên kết bằng chứng giao hàng với đúng kiện/lần giao và đối soát COD theo chính sách đã được thống nhất. Không tự chia COD theo tỷ lệ kg hoặc m³ của số kiện đã xếp.

Bảng kê tải và bảng kê COD có thể dùng chung mã liên kết để đối chiếu, nhưng là hai phạm vi kiểm soát khác nhau. Chênh lệch COD không được giải quyết bằng cách sửa trạng thái xếp tải hoặc xóa kiện đã giao.

## 7. Tiêu chí nghiệm thu có thể kiểm chứng

Các tiêu chí dưới đây minh họa hành vi nghiệp vụ; khi triển khai phải thay dữ liệu bằng cấu hình được đơn vị vận hành chấp thuận.

| Tình huống | Kết quả cần kiểm chứng |
|---|---|
| Tổng sau nhận thêm đúng bằng ngưỡng khối lượng và thể tích | Chỉ đạt nếu quy tắc là `≤`, độ chính xác tính toán đã thống nhất và mọi điều kiện hàng khác đều đạt |
| Vượt khối lượng nhưng còn thể tích | Từ chối cam kết thêm, chỉ rõ vượt bao nhiêu kg và ngưỡng đang dùng |
| Còn kg và m³ nhưng không qua cửa đúng hướng đặt | Không cho xác nhận đã xếp chỉ dựa vào hai tổng tải |
| Thiếu cân hoặc kích thước bắt buộc | Chuyển sang cần xác minh, không thay giá trị thiếu bằng 0 |
| Quét lại kiện đã xếp | Tổng kg/m³ và số kiện không đổi; có phản hồi đã ghi nhận |
| Giữ chỗ chuyển thành đã xếp | Tổng năng lực cam kết không đổi; tổng thực đã xếp tăng đúng một kiện |
| Hai người cùng nhận phần năng lực cuối | Chỉ chấp nhận các quyết định còn thỏa ngưỡng trên tổng dữ liệu nhất quán; quyết định còn lại nhận kết quả cần lập lại phương án |
| Hủy đơn khi kiện vẫn ở trên xe | Không giải phóng tải đã xếp trước khi xác nhận dỡ |
| Cân lại làm tổng vượt ngưỡng | Kế hoạch bị chặn đóng chuyến và có danh sách việc cần xử lý |
| Đổi sang xe nhỏ hơn | Tính lại toàn bộ giới hạn và điều kiện theo xe mới, không kế thừa kết quả đạt của xe cũ |
| Còn sự kiện ngoại tuyến chưa đối soát | Không tuyên bố danh sách xếp cuối cùng đã đầy đủ; áp dụng điều kiện chặn đóng chuyến đã thống nhất |
| Chỉ hai trong ba kiện của một vận đơn được xếp | Bảng kê nêu đúng hai mã kiện, có kế hoạch cho kiện còn lại, không nâng toàn bộ vận đơn thành đã xếp |

Ví dụ kiểm thử có số liệu:

```text
Cho trước:
  Ngưỡng kế hoạch = 1.800 kg; thể tích sử dụng = 12,0 m³.
  Tổng cam kết hiện tại = 1.640 kg và 10,4 m³.
  Kiện E-1 = 60 kg và 0,45 m³; các điều kiện khác đã đạt.
Khi:
  E-1 được giữ chỗ, sau đó quét xác nhận đã xếp hai lần.
Thì:
  Sau giữ chỗ: tổng cam kết = 1.700 kg và 10,85 m³.
  Sau cả hai lần quét: tổng cam kết vẫn = 1.700 kg và 10,85 m³.
  E-1 chỉ xuất hiện một lần trong danh sách kiện thực đã xếp.
```

Cần thống nhất tính bằng đơn vị gốc đủ chính xác, rồi mới làm tròn để hiển thị. Không lấy con số đã làm tròn trên màn hình để quyết định đạt/ngừng ở sát ngưỡng. Thông báo nên nêu cả chỉ số đang vi phạm và hành động tiếp theo, ví dụ: “Không thể giữ chỗ cả lô E: vượt ngưỡng kế hoạch 20 kg. Chọn phương án chia lô được phép hoặc đổi xe.”

## Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân và hệ quả vận hành | Cách sửa cụ thể |
|---|---|---|
| Đếm số đơn hoặc cộng cả pallet lẫn kiện con | Nhầm hồ sơ thương mại với đơn vị vật lý; tải bị thiếu hoặc bị nhân đôi | Tính theo tập đơn vị xếp duy nhất; khai báo phần bao bì/pallet tính một lần. Sai: 1 pallet + toàn bộ kiện con cùng chiếm tải. Đúng: chọn một cấp tổng hợp đã thống nhất |
| Dùng kg tính cước thay kg thực | Lấy dữ liệu định giá cho kiểm tra tải; có thể kết luận sai về năng lực xe | Lưu riêng khối lượng thực, khối lượng quy đổi và đơn vị. Dùng kg thực đã gồm vật tư theo quy ước cho kiểm tra khối lượng |
| Chấp nhận khi còn m³, bỏ qua cửa hoặc khả năng chồng | Tổng thể tích không chứng minh được bố trí; hàng có thể mắc ở cửa hoặc không có mặt sàn phù hợp | Kiểm tra thêm kích thước thông thủy, hướng đặt và chồng xếp. D-1 còn m³ nhưng vẫn phải chờ phương án khác |
| Điền 0 cho cân/kích thước thiếu hoặc mặc định không có yêu cầu bảo quản | Dữ liệu chưa biết bị hiểu thành dữ liệu đạt; nhận hàng vượt năng lực hoặc sai điều kiện | Giữ giá trị thiếu cùng lý do, trả “chưa đủ cơ sở”, phân công người cân/đo hoặc xác nhận yêu cầu trước khi cấp chỗ |
| Cộng tải khi giữ chỗ rồi lại cộng khi quét, hoặc quét lại tiếp tục tăng tải | Nhầm sự kiện với một đơn vị hàng mới; báo hết tải giả và sai bàn giao | Chuyển trạng thái trên cùng mã kiện/xe/chặng; tổng cam kết không đổi khi giữ chỗ thành đã xếp; kiểm tra trùng cả mã sự kiện lẫn trạng thái nghiệp vụ |
| Hủy phân công hoặc hết hạn ngoại tuyến là lập tức nhả chỗ | Bỏ qua kiện đã thực sự lên xe; chỗ được bán lại trong khi xe còn hàng | Chỉ nhả phần đã xếp sau xác nhận dỡ; giữ khóa chờ đối soát khi chưa rõ vật lý; rà lại các giữ chỗ đã dùng nhầm phần nhả |
| Hai người cùng lấy con số tải còn trống cũ; hoặc quyết định theo số làm tròn hiển thị | Không chốt trên tổng năng lực nhất quán/đơn vị đủ chính xác; tổng mới có thể vượt ngưỡng dù từng màn hình xanh | Kiểm tra và ghi nhận cùng phiên bản năng lực; quyết định sau phải tính lại. So sánh bằng đơn vị gốc, chỉ làm tròn khi hiển thị |

## Bài thực hành

Năm bài độc lập, không cộng dồn kết quả. Mọi số liệu là giả định học tập; giới hạn kế hoạch và các điều kiện ghi dưới đây đã được xác nhận cho tình huống tương ứng.

1. **Tính tải cơ bản.** Xe X1 có ngưỡng kế hoạch 1.800 kg, thể tích sử dụng 12,0 m³; đang cam kết 1.640 kg, 10,4 m³. Đề xuất nhận hai kiện E-1, E-2, mỗi kiện 60 kg và 0,45 m³. Được phép tách lô nhưng chưa kiểm tra chỗ đặt hai kiện. Hãy lập bảng tải mới, phần kg/m³ còn lại và danh sách điều kiện cần xác nhận trước khi giữ chỗ chính thức.
2. **Đổi tập kiện nhưng sai điều kiện.** Xe X2 là thùng thường, không duy trì lạnh; ngưỡng 1.800 kg và 12,0 m³. Đang có 400 kg/2,0 m³ và nhóm A 540 kg/3,6 m³, đều phù hợp. Đề xuất ban đầu có B 700 kg/4,8 m³; điều phối muốn bỏ B để nhận C 120 kg/2,0 m³ yêu cầu 2–8 °C. Tính tổng phương án mới, kết luận có được nhận C không và viết thông báo nêu lỗi cùng hành động tiếp theo.
3. **Quét trùng và truy vết.** Xe X3 có bảng kê tập kiện duy nhất tổng 1.640 kg/10,4 m³, đã gồm A-1. Nhật ký có EVT-31 xác nhận A-1 lên X3; EVT-31 được gửi lại, sau đó EVT-32 cũng xác nhận A-1 lên X3. Không có lần dỡ hay chuyển xe. Hãy nêu dữ liệu cần đối chiếu, tổng tải đúng và hai tiêu chí nghiệm thu cho hai dạng lặp. Có cần trừ một kiện khỏi tổng gốc không?
4. **Sai thứ tự và mất mạng.** Xe X4 có ngưỡng 1.800 kg; tải thực đã xếp khác là 1.700 kg. K-9 nặng 80 kg đã được giữ chỗ và xếp vật lý lúc 09:05 khi thiết bị mất mạng. Lệnh hủy giữ chỗ đến máy chủ lúc 09:06; sự kiện xếp của K-9 chỉ đồng bộ lúc 09:10. Một đề xuất P-1 nặng 60 kg được gửi lúc 09:07. Không có bằng chứng K-9 đã dỡ; thể tích và điều kiện khác đều đạt. Hãy lập bảng thời điểm, lượng tải phải bảo vệ, quyết định với P-1 và điều kiện để được đóng chuyến. Chỉ ra cách sửa nếu hệ thống đã nhả 80 kg và nhận P-1.
5. **Thiết kế bàn giao khi xếp một phần và có COD.** Vận đơn VD-55 có ba kiện K-51, K-52, K-53; COD tổng 900.000 đồng. Xe X5 chỉ còn 130 kg/1,0 m³; mỗi kiện 60 kg/0,45 m³ và bố trí tối đa hai kiện đã được xác nhận. Hợp đồng cho phép tách vận chuyển, nhưng quy tắc giao một phần và phân bổ COD chưa được xác nhận. Hãy chọn tập kiện tối đa có thể giữ chỗ, nêu tải còn lại, lập đầu ra bàn giao cho điều phối/kho/giao nhận và viết ba tiêu chí nghiệm thu cho: không nâng toàn bộ vận đơn thành đã xếp; không tự suy COD; đối soát bằng chứng giao hàng với tiền thu khi phát sinh lần giao.

<details>
<summary>Đáp án gợi ý cho 5 bài thực hành</summary>

1. **Bài 1:** Tổng mới là **1.760 kg, 11,3 m³**; còn **40 kg, 0,7 m³**. Hai tổng đạt nhưng mới là phương án số học. Cần xác nhận đúng hai mã kiện, hướng đặt, cửa thùng, vị trí/chồng xếp, điều kiện bảo quản, phân bố/cố định và dữ liệu cân đo còn hiệu lực trước khi giữ chỗ. Phần trống m³ không bảo đảm một kiện bất kỳ có thể đặt được.
2. **Bài 2:** Phương án thay B bằng C là **1.060 kg, 7,6 m³**, còn 740 kg/4,4 m³ nhưng **không được nhận C** trên X2 vì xe không đáp ứng 2–8 °C. Thông báo mẫu: “Không thể nhận nhóm C lên X2: yêu cầu 2–8 °C, xe không có khả năng duy trì lạnh. Chuyển C đến khu chờ phù hợp và giao điều phối chọn xe/khoang đáp ứng.” Chỉ thay đổi yêu cầu khi có xác nhận hợp lệ của bên có thẩm quyền và phù hợp hàng thực tế; không tự xóa thuộc tính để hợp thức hóa tải.
3. **Bài 3:** Đối chiếu mã kiện, xe/chặng, loại nghiệp vụ, trạng thái phân công, mã sự kiện và dấu vết vật lý nếu có xung đột. Tiêu chí thứ nhất: Given EVT-31 đã được chấp nhận, When nhận lại EVT-31, Then phản hồi đã xử lý và tải không đổi. Tiêu chí thứ hai: Given A-1 đã xếp X3, When nhận EVT-32 cùng nghiệp vụ mà không có dỡ, Then vẫn chỉ một A-1, không thêm bàn giao vật lý. Tổng vẫn **1.640 kg/10,4 m³**. Không giảm một kiện khỏi tổng gốc vì tổng đó đã dựa trên tập duy nhất; chỉ hoàn tác phần cộng sai nếu hệ thống thực sự từng đếm trùng.
4. **Bài 4:** Bảng diễn biến hợp lệ như sau:

   | Mốc | Tải cần bảo vệ và hành động |
   |---|---|
   | Trước 09:05 | 1.700 kg đã xếp + 80 kg giữ chỗ = 1.780 kg cam kết |
   | 09:05 | K-9 đã ở trên xe; tải thực là 1.780 kg dù máy chủ chưa nhận quét |
   | 09:06 | Lệnh hủy không phải xác nhận dỡ; giữ 80 kg trong phạm vi chờ đối soát, không công bố 100 kg còn trống |
   | 09:07 | P-1 sẽ làm tổng thành 1.840 kg; không nhận trên phương án hiện tại, vì vượt 40 kg so với ngưỡng kế hoạch |
   | 09:10 | Đối soát quét đến muộn với lệnh hủy; giữ trách nhiệm K-9 ở X4 cho đến khi xác nhận dỡ hoặc chấp nhận kế hoạch còn hiệu lực |

   Xe chỉ có thể đóng khi danh sách và hàng vật lý khớp, mọi sự kiện/giữ chỗ mâu thuẫn đã xử lý, tải và các điều kiện khác đều đạt. Nếu đã nhận P-1, khóa chốt, xác minh P-1 đã ở đâu: hủy/đổi giữ chỗ nếu chưa xếp; nếu đã xếp thì điều chỉnh phương án và xác nhận dỡ hợp lệ hoặc đổi xe. Không sửa cân K-9 hoặc dùng giờ máy chủ để xóa việc xếp thật. 1.840 kg ở đây là vượt **ngưỡng kế hoạch**; không đủ dữ kiện để kết luận quá tải pháp lý.
5. **Bài 5:** Chọn chẳng hạn **K-51, K-52**: 120 kg/0,90 m³, còn **10 kg/0,10 m³**. Ba kiện cần 180 kg/1,35 m³ nên không thể giữ cả ba. Đây là giữ chỗ, chưa phải xác nhận đã xếp. Đầu ra bàn giao:

   | Bên nhận | Nội dung cần chuyển |
   |---|---|
   | Điều phối | VD-55, hai mã giữ chỗ trên X5, K-53 chờ chuyến khác, lý do giới hạn tải và người xử lý tiếp |
   | Kho | Quét riêng K-51/K-52 vào X5, theo dõi K-53 tại vị trí chờ có trách nhiệm; chỉ ghi đã xếp sau xác nhận thực tế |
   | Giao nhận/đối soát COD | Danh sách kiện theo từng chuyến, liên kết VD-55, COD gốc 900.000 đồng; cờ chưa xác nhận chính sách giao một phần/thu tiền, không gán số thu 600.000 đồng theo hai phần ba số kiện |

   Ba tiêu chí: (a) Given chỉ K-51/K-52 được quét xếp, When chốt bảng kê, Then chỉ hai mã đó đã xếp, K-53 còn chờ và VD-55 không có trạng thái “toàn bộ đã xếp”. (b) Given chưa có chính sách COD/giao một phần, When tạo nhiệm vụ giao, Then yêu cầu xác nhận phương án trước khi cam kết giao một phần/thu tiền, không tự chia 900.000 đồng theo kg, m³ hay số kiện. (c) Given đã có chính sách được chấp thuận, When phát sinh lần giao, Then bằng chứng giao hàng ghi đúng kiện thực nhận và mã lần giao; bảng kê COD ghi số phải thu theo chính sách, số thực thu và chênh lệch. Nếu lệch, mở đối soát với người chịu trách nhiệm, không xóa kiện đã giao hoặc sửa trạng thái xếp để cân tiền. Cho phép tách vận chuyển không mặc nhiên cho phép giao một phần hay tự phân bổ COD.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao cùng một đơn hàng ba kiện đi hai chuyến không thể được dùng làm một đơn vị cộng tải duy nhất?
2. Khi nào một phương án bằng đúng ngưỡng kg và m³ vẫn chưa đủ điều kiện xuất phát?
3. Khối lượng quy đổi tính cước và khối lượng thực được dùng cho hai quyết định khác nhau nào?
4. Vì sao giảm số kiện chưa chắc giải quyết được việc không có chỗ xếp, dù tổng m³ đã thấp hơn giới hạn?
5. Nếu chuyến đã qua kiểm tra ở đầu tuyến, nhận thêm hàng tại điểm trung gian có được dùng lại kết quả đó không? Vì sao?
6. Dự phòng kế hoạch và dung sai cân khác nhau thế nào; chúng có cho phép vượt giới hạn bắt buộc không?
7. Bảng kê tải, bằng chứng giao hàng và bảng kê COD chứng minh ba việc khác nhau nào?

<details>
<summary>Đáp án gợi ý cho 7 câu hỏi tự kiểm tra</summary>

1. **Câu 1:** Đơn là yêu cầu thương mại; tải do các kiện vật lý thực tế trên từng xe/chặng tạo ra. Tính cả đơn ở hai chuyến sẽ nhân đôi hoặc che thiếu hàng; phải chỉ rõ mỗi kiện đi chuyến nào và phần chưa đi ai giữ.
2. **Câu 2:** Khi chưa đủ xác nhận bố trí, điều kiện hàng, tải trục/sàn theo phạm vi áp dụng, bao bì hoặc còn sự kiện quét chưa đối soát. Dấu “≤” chỉ giải quyết hai phép so sánh, không thay thế các cổng còn lại; còn cần dùng số chưa làm tròn để kiểm tra ngưỡng.
3. **Câu 3:** Khối lượng quy đổi phục vụ tính cước theo quy tắc dịch vụ; khối lượng thực phục vụ kiểm tra tải vật lý. Kiện nhẹ cồng kềnh có thể có kg tính cước cao nhưng không vì thế được thay khối lượng thực trong kiểm tra xe; thể tích vẫn phải xét riêng.
4. **Câu 4:** Giới hạn có thể nằm ở cửa thùng, mặt sàn, hướng đặt hoặc không được chồng. Bỏ một kiện ở vị trí khác không làm cửa rộng hơn hay biến kiện cứng thành kiện gập được; phải kiểm tra lại phương án bố trí thực tế.
5. **Câu 5:** Không. Tập hàng trên chặng tiếp theo và có thể cả giới hạn tuyến đã thay đổi; cần tính lại theo hàng còn trên xe cộng hàng nhận mới và kiểm tra điều kiện liên quan. Hàng dự kiến dỡ nhưng chưa xác nhận vẫn chiếm tải hiện tại.
6. **Câu 6:** Dự phòng là phần năng lực nội bộ không cấp cho kế hoạch vì lý do đã chốt; dung sai/bất định cân mô tả chất lượng phép đo. Không được dùng bên nào làm quyền vượt giới hạn bắt buộc hoặc trừ cùng một phần hai lần; phải quy định cách xử lý sát ngưỡng bằng bằng chứng và thẩm quyền phù hợp.
7. **Câu 7:** Bảng kê tải xác nhận tập kiện trên xe/chặng; bằng chứng giao hàng xác nhận người nhận đã nhận kiện nào trong lần giao nào; bảng kê COD đối chiếu nghĩa vụ thu với tiền thực thu/bàn giao. Một kiện đã lên xe chưa chứng minh đã giao hay đã thu tiền, nên ba loại bằng chứng phải liên kết nhưng không thay thế nhau.

</details>

## Checklist nghiệm thu

- [ ] Danh sách tải xác định bằng mã kiện/đơn vị xếp duy nhất; không cộng đồng thời pallet và kiện con.
- [ ] Khối lượng thực, kích thước bao gói và đơn vị đo có nguồn/phiên bản; giá trị thiếu không bị chuyển thành 0.
- [ ] Giới hạn xe/chặng có hiệu lực và dự phòng nội bộ được tách rõ; không gọi vượt ngưỡng kế hoạch là vượt pháp lý khi chưa đủ căn cứ.
- [ ] Phép tính m³ và kg dùng độ chính xác gốc; ca đúng bằng ngưỡng và vượt rất nhỏ đều được kiểm thử.
- [ ] Giữ chỗ còn hiệu lực và đã xếp tạo hai tập không giao nhau; chuyển trạng thái không tăng tải cam kết lần hai.
- [ ] Có xác nhận cửa thùng, hướng đặt, chồng xếp, bảo quản, phân bố tải và thiết bị xếp/dỡ theo điều kiện áp dụng.
- [ ] Kiểm thử quét lặp cùng mã sự kiện, khác mã sự kiện nhưng cùng nghiệp vụ và xung đột cùng kiện ở xe khác.
- [ ] Hủy phân công/hết hạn giữ chỗ khi ngoại tuyến không giải phóng hàng đã xếp hoặc chưa rõ vị trí; có người chịu trách nhiệm đối soát.
- [ ] Hai quyết định nhận hàng đồng thời không thể cùng sử dụng vượt phần năng lực còn lại.
- [ ] Trước đóng chuyến, bảng kê khớp hàng vật lý; mọi sự kiện chờ và thay đổi xe/số đo đều được xử lý, đánh giá lại.
- [ ] Xếp một phần ghi đúng mã kiện đi/ở lại và kế hoạch tiếp theo; không coi vận đơn đã giao hoặc tự chia COD theo tải.
- [ ] Nhật ký lưu tổng trước/sau, lý do chặn, phiên bản dữ liệu và người xử lý; bằng chứng giao hàng/COD liên kết đúng kiện và lần giao khi bàn giao sang đầu cuối.

## Tổng kết

Một quyết định xếp tải đáng tin cậy phải chứng minh được đồng thời giới hạn số lượng vật lý, khả năng bố trí và điều kiện hàng, đồng thời truy ngược được tới đúng kiện, đúng xe và đúng chặng. Một bảng kê “đủ số đơn” hoặc một thanh phần trăm m³ màu xanh chưa phải bằng chứng đủ điều kiện xuất phát.

## Tài liệu tham khảo

Các nguồn dưới đây dùng tra cứu thuật ngữ, nhận diện và kiểm soát xếp tải; các ngưỡng số trong bài là giả định, không được trích như giới hạn pháp luật hoặc khuyến cáo áp dụng cho mọi xe.

1. [UNECE — Code of Practice for Packing of Cargo Transport Units (CTU Code)](https://unece.org/) — Tra cứu đánh giá đơn vị vận tải, phân bố/cố định hàng, đóng xếp và thông tin trách nhiệm; đặc biệt phần đóng xếp trong đơn vị vận tải. Đối chiếu theo phương tiện và quy trình thực tế, không chỉ tỷ lệ lấp đầy m³.
2. [GS1 — General Specifications](https://ref.gs1.org/standards/genspecs/) — Tra cứu nhận diện đơn vị logistics, SSCC và nhãn logistics để thiết kế quan hệ pallet–kiện, nhận diện duy nhất và tránh cộng tải trùng cấp.
3. [GS1 — EPCIS Standard](https://ref.gs1.org/standards/epcis/) — Tra cứu mô hình sự kiện, thời điểm, địa điểm, bước nghiệp vụ và quan hệ đóng gộp để thiết kế nhật ký xếp/dỡ, đối soát sự kiện đến muộn; đây không phải chuẩn cấp quyền vượt tải.
