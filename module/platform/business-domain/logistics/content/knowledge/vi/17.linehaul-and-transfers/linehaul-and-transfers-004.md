# Chuyển tải tại điểm trung gian và kiểm soát hàng qua từng xe

> **Trọng tâm bài học:** Kiểm soát đường đi và chuỗi bàn giao của từng kiện qua điểm trung gian, từ xe đến đến đúng xe đi, kể cả phần thiếu, thừa và chưa được phép đi tiếp.
> **Nguyên tắc cốt lõi:** Tách kế hoạch, quan sát vật lý và xác nhận trách nhiệm; chỉ chuyển trạng thái cho đúng tập kiện có bằng chứng hợp lệ, không suy từ tổng số, trạng thái chuyến hay một lượt quét đơn lẻ.

## Mục tiêu học tập

- Mô tả luồng chuyển tải qua khu chờ và chuyển trực tiếp giữa hai xe, kèm các cổng xác nhận nhận, xếp và xuất bến.
- Phân biệt đơn hàng, vận đơn, kiện hàng, lần giao, chuyến và phương tiện để truy trách nhiệm qua từng chặng.
- Thiết kế bộ dữ liệu sự kiện và chứng từ đủ truy vết vị trí, bên giữ hàng, bảng kê có phiên bản và lần bàn giao.
- Tính tập khớp, thiếu, thừa và tồn vật lý theo mã kiện, không bù trừ chênh lệch bằng tổng số lượng.
- Xử lý nhận một phần, quét trùng, sai thứ tự, mất kết nối và thay xe mà không tạo hai vị trí hợp lệ đồng thời.
- Viết quy tắc và tiêu chí nghiệm thu dựa trên nhật ký quét, bảng kê và xác nhận bàn giao; kiểm chứng việc chuyển tải không tạo lần giao cuối hoặc giao dịch COD.

## 1. Bài toán nghiệp vụ của một điểm chuyển tải

Chuyển tải là đưa hàng từ một chặng vận chuyển sang chặng khác tại điểm trung gian. Hàng có thể đi từ xe đến xuống khu chờ rồi lên xe đi, hoặc chuyển trực tiếp giữa hai xe theo một quy trình được kiểm soát. Mục tiêu không chỉ là cho xe rời điểm đúng giờ, mà còn trả lời được với từng kiện:

- Kiện được dự kiến đến trên chuyến nào, thực tế đã đến hay chưa?
- Ai đang giữ hàng và bằng chứng bàn giao gần nhất là gì?
- Kiện đang nằm trên xe, tại cửa nhận, trong ô chờ hay tại khu xử lý ngoại lệ?
- Kiện được phép đi tiếp theo tuyến nào và đã thực sự lên đúng xe chưa?
- Nếu thiếu, thừa, hư hỏng hoặc quét sai, chênh lệch được mở ở đâu và ai xử lý?

Bài học thuộc phạm vi phân tích nghiệp vụ logistics: luồng vận tải, hiện diện vật lý, bàn giao trách nhiệm, trạng thái kiện và chứng từ. Không đi sâu vào thiết kế hệ thống định vị, thuật toán tối ưu tuyến hoặc kiến trúc kết nối ngoài tác động của chúng đến vận hành chuyển tải.

**Nguyên tắc xuyên suốt:** kế hoạch, quan sát thực tế và xác nhận nghiệp vụ là ba lớp thông tin khác nhau. Phân công một kiện vào xe không chứng minh kiện đã lên xe. Xe đến cổng không chứng minh mọi kiện trên bảng kê đã được nhận. Một lần quét không tự động là một lần bàn giao nếu quy trình còn yêu cầu kiểm đếm hoặc người nhận xác nhận.

## 2. Xác định đúng đối tượng và ranh giới trách nhiệm

### 2.1. Không gộp đơn hàng, vận đơn, kiện hàng và lần giao

| Đối tượng | Ý nghĩa trong luồng chuyển tải | Điều không được suy ra tự động |
|---|---|---|
| Đơn hàng | Yêu cầu thương mại của khách, có thể gồm nhiều dòng hàng và nhiều kiện | Một đơn đến điểm trung chuyển không có nghĩa tất cả kiện của đơn đều đến |
| Vận đơn | Hồ sơ vận chuyển gắn với dịch vụ, nơi gửi, nơi nhận và các điều kiện liên quan | Một vận đơn không nhất thiết tương ứng đúng một kiện |
| Kiện hàng | Đơn vị vật lý cần kiểm soát theo mã kiện duy nhất | Quét một kiện không xác nhận các kiện còn lại cùng vận đơn |
| Lần giao | Một lần thực hiện giao cho người nhận cuối theo quy trình giao nhận | Bàn giao giữa hai xe không phải một lần giao cuối và không làm tăng số lần giao thất bại |
| Đơn vị gom hàng | Bao, lồng, pallet hoặc đơn vị chứa nhiều kiện theo danh sách thành viên | Quét mã bao không chứng minh từng kiện bên trong nếu danh sách, niêm phong và điều kiện nhận theo bao chưa hợp lệ |
| Chặng vận chuyển | Đoạn di chuyển có điểm đi, điểm đến và phạm vi trách nhiệm xác định | Xe đổi không nhất thiết làm thay đổi điểm đến thương mại của vận đơn |
| Chuyến xe | Một lượt vận hành cụ thể theo lịch và tuyến | Biển số xe không định danh duy nhất một chuyến, vì xe được sử dụng nhiều lượt |

Ví dụ một đơn gồm ba kiện K1, K2, K3 đi qua điểm H. K1 và K2 đã đến H, còn K3 bị thiếu khi dỡ hàng. Hệ thống phải thể hiện được trạng thái khác nhau của từng kiện. Trạng thái tổng hợp của vận đơn có thể là “đang trung chuyển một phần”; không được chuyển cả vận đơn thành “đã nhận đủ tại H”. Tên trạng thái tổng hợp cần phù hợp với từ điển trạng thái của doanh nghiệp.

### 2.2. Xe, chuyến và chặng cần liên kết nhưng không thay thế nhau

Một kiện nên truy được ít nhất chuỗi:

```text
Mã kiện
  → chặng vận chuyển
  → chuyến xe thực hiện
  → phương tiện được sử dụng trong khoảng hiệu lực
  → bảng kê và phiên bản bảng kê
  → lần bàn giao tương ứng
```

Khi thay xe giữa đường, không sửa biển số trong lịch sử rồi làm như kiện luôn nằm trên xe mới. Cần ghi nhận kết thúc đoạn sử dụng xe cũ, điểm đổi xe, các kiện thực tế bàn giao và thời điểm xe mới bắt đầu giữ hàng. Doanh nghiệp có thể biểu diễn việc này bằng chặng con hoặc bản ghi thay phương tiện; cách biểu diễn nào cũng phải truy được lịch sử vật lý.

### 2.3. Tách vị trí, người giữ hàng và trạng thái vận chuyển

Ba câu hỏi này có thể có câu trả lời khác nhau:

- **Vị trí đã xác minh gần nhất:** ô chờ H-C-02, cửa dỡ số 3 hoặc xe V2.
- **Bên giữ hàng theo bàn giao:** tổ nhận hàng H, đơn vị vận tải chuyến T1 hoặc tổ xếp hàng.
- **Trạng thái nghiệp vụ:** chờ đối soát, đã nhận tại H, đã xếp lên xe, đang vận chuyển.

Bài học dùng chính sách minh họa: khi bên nhận xác nhận danh sách kiện và điều kiện bàn giao hợp lệ, hệ thống chuyển trách nhiệm giữ hàng cho bên nhận đối với đúng các kiện được chấp nhận. Kiện mới quét ở cửa nhận nhưng chưa được xác nhận vẫn có dấu vết vị trí thực tế và người đang xử lý; trách nhiệm bàn giao trước đó chưa được tự ý xóa.

Doanh nghiệp khác có thể chọn mốc chuyển trách nhiệm khác, chẳng hạn khi hoàn tất quét nhận theo một quy trình đã được ủy quyền. BA phải chốt mốc này với vận hành, không suy đoán từ tên nút “Nhận hàng”. Trách nhiệm bồi thường khi có tranh chấp còn phụ thuộc hợp đồng và kết quả xử lý, không đồng nhất với trường “bên đang giữ hàng” trên màn hình.

## 3. Luồng chuyển tải chuẩn và các cổng kiểm soát

```mermaid
flowchart TD
    A["Báo trước chuyến đến và phiên bản bảng kê"] --> B["Xe đến: kiểm tra chuyến và chứng từ"]
    B --> C["Mở phiên nhận: dỡ, quét và kiểm tra tình trạng"]
    C --> D["Đối soát tập dự kiến và tập thực nhận"]
    D -->|Kiện hợp lệ| E["Xác nhận nhận đúng tập kiện"]
    D -->|Có chênh lệch| X["Mở hồ sơ; giữ kiện ngoại lệ nếu có"]
    X -->|Đã xác minh và được phép nhận| E
    E --> F["Đưa vào ô chờ hoặc cửa chuyển trực tiếp"]
    F --> G["Phân chuyến đi và kiểm tra tuyến"]
    G --> H["Quét xếp đúng chuyến và xe"]
    H --> I["Đối soát bảng kê cuối và xác nhận bàn giao"]
    I --> J{"Đủ điều kiện xuất bến?"}
    J -->|Có| K["Xe rời điểm: chỉ cập nhật tập thực đi"]
    J -->|Chưa| L["Giữ chuyến chờ bổ sung hoặc hiệu chỉnh"]
    L --> I
```

Nhánh chênh lệch được quản lý song song với phần đã chấp nhận. Kiện thiếu chưa tìm thấy không đi theo nhánh xác nhận nhận; chỉ kiện thực tế được xác minh và đáp ứng chính sách mới được đi tiếp.

### 3.1. Trước khi xe đến

Điểm H nhận thông tin chuyến đến, xe dự kiến, điểm xuất phát, giờ dự kiến, bảng kê và danh sách đơn vị gom hàng. Đây là dữ liệu chuẩn bị nhân sự, cửa dỡ và chuyến nối tiếp, chưa phải tồn thực tế tại H.

Bảng kê phải có định danh và phiên bản. Nếu nơi gửi bổ sung hoặc rút kiện sau khi phát hành, cần biết phiên bản nào có hiệu lực và bên nào đã nhận được thay đổi. Không dùng việc chỉnh bảng kê sau khi thấy thiếu hàng để làm biến mất chênh lệch mà không để lại bằng chứng điều chỉnh.

### 3.2. Khi xe đến và bắt đầu dỡ

Xác minh đúng chuyến, phương tiện và điểm nhận. Ghi nhận xe đến riêng với việc hàng được nhận. Khi có niêm phong, ghi mã niêm phong, tình trạng thực tế và bằng chứng kiểm tra theo chính sách của doanh nghiệp. Niêm phong nguyên vẹn là một bằng chứng về điều kiện vận chuyển, không thay thế hoàn toàn kiểm soát danh sách hàng.

Khi mở phiên nhận hàng:

- Chốt phạm vi bảng kê dùng để đối soát.
- Xác định bên giao, bên nhận và người thao tác.
- Quét kiện hoặc đơn vị gom hàng theo phương thức được phép.
- Ghi nhận tình trạng bao bì, hư hỏng quan sát được và kiện chưa đọc được mã.
- Đưa kiện thừa, sai tuyến hoặc nghi ngờ sai định danh vào luồng ngoại lệ; không tự gắn vào một vận đơn bất kỳ chỉ để đủ số lượng.

### 3.3. Xác nhận nhận từng phần

Một bàn giao có thể nhận đủ, nhận một phần hoặc chưa thể kết luận. Trường hợp nhận một phần phải chỉ rõ tập kiện được nhận và tập kiện còn tranh lệch. Không áp một trạng thái duy nhất cho mọi dòng của bảng kê.

Ví dụ bảng kê có 100 kiện, thực nhận xác minh được 98 kiện. Nếu quy trình cho phép nhận một phần, 98 kiện có thể được đưa vào luồng đi tiếp, còn 2 kiện phải có hồ sơ thiếu. Không cần giữ toàn bộ 98 kiện chờ tìm hai kiện thiếu, trừ khi có ràng buộc dịch vụ, bao gom, điều kiện hàng hóa hoặc yêu cầu nghiệp vụ khác. Ngược lại, không được đóng bàn giao thành “đủ 100” để kịp giờ xuất chuyến.

Cần phân biệt:

- **Đã kết thúc phiên kiểm đếm:** nhân viên không còn tiếp tục quét trong phiên đó.
- **Đã nhận đủ:** toàn bộ danh sách dự kiến đã được đối chiếu và chấp nhận.
- **Đã đóng có chênh lệch:** phần chấp nhận đã được ký nhận, phần thiếu/thừa được dẫn chiếu sang hồ sơ còn mở.

Một phiên kết thúc không nhất thiết đồng nghĩa mọi chênh lệch đã được giải quyết.

### 3.4. Phân tuyến và chờ chuyến nối tiếp

Kiện đã nhận được đưa vào ô chờ có mã vị trí hoặc chuyển thẳng tới cửa xếp. Hệ thống kiểm tra điểm đến chặng tiếp theo, loại dịch vụ và các ràng buộc xếp hàng do vận hành quy định. Kiện đã phân chuyến nhưng chưa xếp vẫn là hàng đang ở điểm H.

Nếu kiện lỡ chuyến nối tiếp, cần giữ lịch sử phân chuyến cũ, lý do không đi được, chuyến thay thế và ảnh hưởng đến cam kết vận chuyển. Không đổi ngày dự kiến một cách âm thầm để che khuất việc lỡ chuyến.

### 3.5. Xếp xe, bàn giao và xuất bến

Mỗi lần quét xếp phải kiểm tra kiện đủ điều kiện đi và đang được xếp vào đúng chuyến đang mở. Mã chuyến trên thiết bị, cửa xếp và phương tiện thực tế cần được đối chiếu; chỉ kiểm tra tuyến đích là chưa đủ vì cùng tuyến có thể có nhiều chuyến.

Trước khi xuất bến, đối soát:

1. Danh sách dự kiến đi so với danh sách đã được xác minh xếp.
2. Danh sách đang nằm trên xe so với bảng kê xuất cuối cùng.
3. Kiện còn bị giữ do chênh lệch hoặc chưa được chấp nhận.
4. Các lần xếp rồi dỡ xuống trước khi xe chạy.
5. Bên nhận trách nhiệm trên chặng đi và chứng từ bàn giao.

Nếu cho phép xuất thiếu so với kế hoạch ban đầu, phải chốt bảng kê cuối theo hàng thực đi, ghi lý do phần còn lại, người phê duyệt và chuyến xử lý tiếp. Bảng kê cũ vẫn được giữ để truy vết thay đổi kế hoạch. Không được ghi xuất cả các kiện chưa có bằng chứng lên xe.

Sự kiện xe rời điểm áp dụng cho chuyến. Chỉ các kiện thuộc danh sách thực đi đã được xác nhận mới được chuyển sang trạng thái đang vận chuyển trên chặng đó.

### 3.6. Chuyển trực tiếp giữa hai xe

Chuyển trực tiếp giúp giảm thời gian lưu, nhưng không phải lý do bỏ qua hai mốc nhận và giao. Với mỗi kiện vẫn cần có:

- Nguồn đi ra: chuyến, xe, bên giao.
- Điểm và thời gian chuyển thực tế.
- Xác nhận nhận hợp lệ hoặc mốc chuyển trách nhiệm tương đương.
- Đích đi vào: chuyến, xe, bên nhận.
- Kết quả kiểm tra tuyến và tình trạng kiện.

Nếu doanh nghiệp dùng một thao tác xác nhận gộp, kết quả vẫn phải tạo được hai quan hệ nghiệp vụ có liên kết, thay vì làm kiện “nhảy xe” không có dấu vết. Kiện không cần có thời gian lưu dương trong ô chờ, nhưng chuỗi trách nhiệm không được có khoảng trống không giải thích được.

## 4. Nhật ký sự kiện, chứng từ và trạng thái

### 4.1. Bộ dữ liệu tối thiểu cho sự kiện chuyển tải

| Nhóm | Trường cần cân nhắc | Lý do nghiệp vụ |
|---|---|---|
| Định danh | Mã sự kiện, mã kiện, mã vận đơn liên quan | Chống ghi lặp và truy đúng đơn vị vật lý |
| Hành động | Đến điểm, quét dỡ, xác nhận nhận, phân chuyến, quét xếp, dỡ khỏi xe, xác nhận giao, xe rời điểm | Không trộn quan sát với xác nhận trách nhiệm |
| Nguồn và đích | Điểm, vị trí, chuyến, chặng, xe trước/sau nếu có | Tái dựng đường đi qua từng xe |
| Thời gian | Thời điểm phát sinh, thời điểm máy chủ nhận, múi giờ hoặc độ lệch, thứ tự cục bộ nếu có | Phân biệt sự kiện đến muộn với thao tác xảy ra muộn |
| Người thực hiện | Người dùng, vai trò, bên giao/nhận, thiết bị hoặc nguồn tích hợp | Làm rõ ai quan sát và ai có quyền xác nhận |
| Chứng từ | Mã bàn giao, phiên bản bảng kê, đơn vị gom hàng và niêm phong nếu có | Đối chiếu sự kiện với phạm vi đã ký nhận |
| Kết quả | Chấp nhận, từ chối, chờ đối soát; mã lý do | Không coi sự kiện gửi lên là tự động hợp lệ |
| Bằng chứng | Ảnh, biên bản, chữ ký/xác nhận phù hợp; liên kết tới bản gốc | Điều tra sai lệch và nghiệm thu |
| Hiệu chỉnh | Sự kiện gốc được điều chỉnh, lý do, người phê duyệt | Sửa sai mà không xóa lịch sử |

Không phải mọi thao tác đều cần chữ ký hay ảnh. BA cần xác định bằng chứng tối thiểu cho từng loại bàn giao theo mức rủi ro và thỏa thuận vận hành. Bằng chứng giao hàng cuối cùng, thường gọi là POD, không thay thế chứng từ bàn giao trung chuyển; chữ ký của tài xế nhận chuyến không chứng minh người nhận cuối đã nhận hàng.

### 4.2. Mô hình trạng thái minh họa ở cấp kiện

Tên trạng thái dưới đây là ví dụ, cần ánh xạ sang hệ thống thực tế:

| Sự kiện | Điều kiện chính | Kết quả được phép |
|---|---|---|
| Xe đến H | Đúng chuyến và điểm đến | Ghi nhận chuyến đến; kiện chỉ có thông tin dự kiến đến cho tới khi được xác minh |
| Quét dỡ tại H | Đọc được định danh; nguồn nhận xác định | Ghi nhận quan sát tại H, chờ kiểm tra/xác nhận nếu quy trình yêu cầu |
| Xác nhận nhận | Đúng kiện; kiểm tra và bàn giao đạt; người xác nhận có quyền | Kiện đã nhận tại H, cập nhật bên giữ hàng theo chính sách |
| Phân chuyến đi | Có tuyến/chuyến phù hợp | Kiện được dự kiến đi; chưa đổi vị trí thành trên xe |
| Quét xếp | Đúng chuyến; kiện đủ điều kiện; không xung đột với xe khác | Kiện đã xếp lên chuyến, chờ đối soát và bàn giao |
| Xác nhận giao cho xe đi | Có đủ danh sách thực giao và xác nhận hợp lệ | Ghi nhận trách nhiệm chặng đi; chưa suy ra xe đã rời điểm |
| Xe rời điểm | Bảng kê cuối đã chốt; điều kiện xuất bến đạt | Các kiện thuộc tập thực đi chuyển thành đang vận chuyển |
| Xác nhận dỡ xuống trước xuất bến | Có kiện đang xếp; có lý do và vị trí nhận lại | Kiện trở về điểm H, loại khỏi tập thực đi và đối soát lại bàn giao liên quan |

Các cờ như “hư hỏng”, “thiếu bằng chứng”, “sai tuyến”, “chờ xử lý chênh lệch” nên được phân tích như điều kiện hoặc trạng thái ngoại lệ có vòng đời riêng. Nếu ép tất cả vào một trường trạng thái duy nhất, hệ thống dễ mất thông tin rằng kiện vừa đang ở H vừa đang bị giữ do hư hỏng.

### 4.3. Trạng thái tổng hợp không được che mất phần chưa hoàn thành

Vận đơn có nhiều kiện cần có quy tắc tổng hợp rõ ràng. Ví dụ chỉ được nói “đã qua H đủ” khi tất cả kiện thuộc phạm vi vận chuyển cần qua H đã có nhận/xuất tương ứng và không còn chênh lệch thuộc mốc đó. Nếu một số kiện đi tiếp còn một số đang giữ, hiển thị số lượng và trạng thái từng phần.

Tương tự, trạng thái “chuyến đã đóng” cần nói rõ đóng vận hành hay đã đối soát đầy đủ. Có thể một chuyến đã rời điểm nhưng hồ sơ thiếu kiện từ chuyến đến vẫn còn mở. Không dùng việc đóng chuyến để tự động đóng hồ sơ mất hàng.

## 5. Đối soát bằng tập mã và phương trình cân bằng

### 5.1. Đếm đúng số lượng chưa đủ

Gọi:

- `E`: tập mã kiện dự kiến theo phiên bản bảng kê đến được chốt.
- `R`: tập mã kiện thực nhận đã được xác minh trong phạm vi bàn giao.
- `M = E ∩ R`: tập khớp.
- `S = E \ R`: tập thiếu so với dự kiến.
- `X = R \ E`: tập thừa so với dự kiến.

Khi đó:

```text
Số dự kiến = số khớp + số thiếu
Số thực nhận = số khớp + số thừa
```

Hai tổng có thể bằng nhau dù mã kiện không khớp. Một kiện thiếu và một kiện thừa không được bù trừ rồi kết luận nhận đủ.

Chỉ đưa mã kiện đã xác minh vào `R`. Với vật thể chưa đọc được mã, phải có hồ sơ tạm và vị trí giữ, không tạo bừa mã kiện chính thức. Danh sách vật thể chưa định danh cần được đối soát song song để không mất dấu hàng vật lý.

### 5.2. Tồn tại điểm và hàng trên xe là hai phạm vi khác nhau

Với các kiện đã định danh, trong cùng khoảng kiểm kê và cùng chính sách ghi nhận:

```text
Hàng vật lý cuối kỳ tại điểm
= hàng vật lý đầu kỳ tại điểm
+ hàng xác minh đi vào điểm
- hàng xác minh đi ra khỏi điểm
```

Cần tách tối thiểu các ngăn: khu nhận, khu chờ, khu ngoại lệ và hàng đã xếp đang chờ xe rời điểm. Nếu “tồn tại điểm” của báo cáo loại hàng đã xếp lên xe dù xe còn đỗ tại sân, phải ghi rõ phạm vi đó. Không so hai báo cáo có phạm vi vị trí khác nhau rồi kết luận mất hàng.

Theo từng xe và chuyến:

```text
Tập kiện hiện trên xe
= tập kiện đầu đoạn
  + kiện xếp được xác nhận
  - kiện dỡ được xác nhận
```

Đây là phép cập nhật theo mã kiện và thứ tự nghiệp vụ, không phải cộng trừ mọi lượt quét. Quét lại cùng kiện không làm tăng số kiện trên xe. Chuyển từ xe V1 sang V2 phải tạo được một lần ra khỏi V1 và một lần vào V2 có liên kết, không phải hai tồn đồng thời.

### 5.3. Khi nhận theo bao hoặc pallet

Nếu được phép nhận theo đơn vị gom hàng, cần đặc tả:

1. Danh sách thành viên và phiên bản tại thời điểm đóng gom.
2. Quan hệ cha–con có hiệu lực, không để một kiện nằm trong hai đơn vị gom đang hoạt động trái với mô hình vật lý.
3. Điều kiện nhận nguyên đơn vị, bao gồm niêm phong khi áp dụng.
4. Cách mở gom và kiểm đếm chi tiết khi có nghi ngờ hoặc chuyển chia tuyến.
5. Việc kết quả nhận được kế thừa từ đơn vị gom hay được xác minh trực tiếp ở từng kiện.

Không cộng “1 bao” với “20 kiện trong bao” thành 21 đơn vị cùng loại. Báo cáo phải phân biệt số đơn vị chứa và số kiện thành viên. Khi phát hiện danh sách trong bao sai, phải hiệu chỉnh quan hệ với bằng chứng, không hồi tố làm biến mất kết quả kiểm đếm đã xảy ra.

## 6. Các ngoại lệ cần được thiết kế ngay từ đầu

### 6.1. Thiếu, thừa, hư hỏng và sai tuyến

| Tình huống | Cách kiểm soát | Kết quả cần lưu |
|---|---|---|
| Thiếu so với bảng kê đến | Kiểm lại điểm dỡ, xe và danh sách nguồn; mở hồ sơ thiếu | Mã kiện thiếu, chuyến nguồn, bên xử lý, bằng chứng và hạn phản hồi |
| Thừa nhưng có mã hợp lệ | Ghi nhận hiện diện, giữ riêng, xác minh nguồn và tuyến | Không tự sửa bảng kê cũ; có quyết định nhận bổ sung hoặc chuyển xử lý |
| Không đọc được mã | Cấp mã tham chiếu ngoại lệ, lưu vị trí và ảnh phù hợp, xác minh danh tính | Không tạo trùng kiện hoặc gắn nhầm vận đơn |
| Hư hỏng bao bì hoặc kiện | Ghi nhận tại mốc phát hiện, hạn chế đi tiếp nếu chính sách yêu cầu | Tình trạng, ảnh/biên bản, bên cùng xác nhận và quyết định xử lý |
| Đúng mã nhưng sai chuyến đi | Từ chối xếp hoặc cảnh báo có chặn theo chính sách | Không làm đổi tuyến mặc định chỉ vì có lần quét sai |
| Kiện đã nhận tại điểm khác | Đưa vào xung đột xác minh | Không tự ghi đè vị trí mới nhất chỉ theo thời gian máy chủ nhận |

Một hồ sơ chênh lệch cần có chủ xử lý, trạng thái, hành động tiếp theo và mốc theo dõi. Việc tìm thấy kiện phải liên kết về hồ sơ ban đầu. “Đã tìm thấy” chưa có nghĩa “đã đi đúng tuyến”; có thể vẫn phải lập chuyến điều chuyển bổ sung.

### 6.2. Quét trùng và thao tác đồng thời

Cần phân biệt hai loại:

- Thiết bị gửi lại đúng một sự kiện do chưa nhận được phản hồi: cùng mã sự kiện chỉ có một tác động nghiệp vụ.
- Nhân viên quét lại cùng mã kiện, tạo sự kiện khác: lưu được dấu vết thao tác nhưng không nhân đôi số lượng hoặc tạo thêm lần chuyển trách nhiệm giống hệt.

Khóa chống lặp không nên chỉ là mã kiện vì một kiện hợp lệ phải được quét nhiều lần ở các mốc khác nhau. Phải xét hành động, phiên bàn giao/chuyến và ngữ cảnh hiệu lực.

Nếu hai cửa xếp đồng thời quét cùng kiện vào hai chuyến, tại thời điểm xác nhận chỉ được có một quan hệ đang nằm trên xe hợp lệ. Thao tác xung đột phải bị chặn hoặc đưa vào xử lý, hiển thị chuyến đang giữ kiện. Không giải quyết bằng cách để sự kiện đến sau âm thầm ghi đè sự kiện trước.

### 6.3. Mất kết nối và đồng bộ muộn

Thiết bị ngoại tuyến cần lưu được mã sự kiện bền vững, thời điểm thao tác, phiên bàn giao/chuyến, người dùng và thứ tự thao tác cục bộ. Khi có mạng, gửi lại không được làm nhân đôi nhận hàng hoặc xếp hàng.

Quy trình phải lựa chọn rõ một trong các cách vận hành:

- Chặn xác nhận xuất bến khi dữ liệu bắt buộc chưa được đối soát trên hệ thống.
- Cho phép quy trình dự phòng đã được phê duyệt, với danh sách hàng thực đi, người chịu trách nhiệm, bằng chứng và điều kiện đồng bộ/đối soát sau đó.

Không được diễn giải “cho phép quét ngoại tuyến” thành “tự do xuất mọi kiện chưa xác minh”. Màn hình cần phân biệt đã lưu trên thiết bị, đã gửi, máy chủ đã chấp nhận và đang có xung đột. Nhân viên phải biết thao tác nào còn chưa trở thành xác nhận nghiệp vụ chính thức.

### 6.4. Sự kiện sai thứ tự và đồng hồ thiết bị lệch

Ví dụ độc lập: quét xếp K10 phát sinh lúc 08:36 trên thiết bị ngoại tuyến nhưng đến máy chủ lúc 08:44, trong khi bản ghi xe rời điểm có lúc 08:42. Nếu nhìn thứ tự máy chủ nhận, hệ thống có thể tưởng kiện được xếp sau khi xe đi.

Cần kiểm tra thời điểm phát sinh, chuỗi thao tác, phiên chuyến, bằng chứng xuất bến và chính sách dự phòng. Nếu có đủ bằng chứng hợp lệ rằng K10 đã nằm trên xe trước khi xuất bến, sự kiện muộn có thể hoàn thiện lịch sử mà không kéo trạng thái hiện tại về “đang xếp”. Nếu chưa đủ bằng chứng, tạo xung đột để xác minh; không tự đưa K10 vào bảng kê xuất đã ký chỉ để khớp.

Thời gian thiết bị không phải nguồn chân lý tuyệt đối. Không chỉ sắp xếp tất cả sự kiện theo dấu thời gian rồi áp lại trạng thái, vì đồng hồ có thể lệch hoặc dữ liệu mâu thuẫn về xe và vị trí. Cần xét quan hệ trước–sau hợp lệ và bằng chứng bàn giao.

### 6.5. Quét sai, dỡ lại và đổi xe

Nếu một kiện bị quét xếp nhầm nhưng thực tế chưa lên xe, phải có nghiệp vụ hủy xác nhận sai kèm lý do và người có quyền. Nếu kiện đã lên xe rồi được dỡ xuống, đó là một dịch chuyển vật lý thật cần có sự kiện dỡ và vị trí nhận lại. Hai trường hợp không được dùng chung thao tác xóa dòng.

Khi xe đã rời điểm, không cho nhân viên tùy ý xóa kiện khỏi chuyến. Việc phát hiện bảng kê sai sau xuất bến phải đi qua quy trình hiệu chỉnh và xác minh thực tế với các bên liên quan. Lịch sử gốc và bản điều chỉnh đều được giữ.

Khi đổi phương tiện, đối soát danh sách ra xe cũ và vào xe mới theo từng kiện hoặc đơn vị gom đủ điều kiện. Nếu chỉ chuyển được một phần, các kiện chưa chuyển vẫn phải có vị trí và bên giữ hàng riêng; không đổi xe cho toàn bộ chuyến bằng một lần cập nhật tổng thể không có danh sách thực chuyển.

## 7. Sản phẩm mẫu: tám kiện dự kiến, một thiếu và một thừa

### 7.1. Dữ kiện

Đây là tình huống học tập giả định, không phải số liệu của doanh nghiệp cụ thể.

Xe V1 của chuyến T-AH từ A đến điểm H. Bảng kê đến `BK-AH-01`, phiên bản 1, có tám kiện từ P01 đến P08:

| Tập kiện | Chặng đi dự kiến từ H | Chuyến đi dự kiến |
|---|---|---|
| P01, P02, P03, P04, P05 | H → C | T-HC, xe V2 |
| P06, P07, P08 | H → D | T-HD, xe V3 |

Giả định trước phiên nhận này, H không có kiện nào thuộc phạm vi ví dụ. Sau dỡ và xác minh, thực nhận tại H là P01, P02, P03, P04, P06, P07, P08 và P09. P09 có mã đọc được nhưng không nằm trong bảng kê đến; nguồn và tuyến đi của P09 chưa được xác nhận. P05 chưa tìm thấy. Tất cả kiện thực nhận đều đã dỡ khỏi V1; P09 được ghi nhận tại khu ngoại lệ, chưa đủ điều kiện xếp đi.

### 7.2. Đối soát nhận

```text
E = {P01, P02, P03, P04, P05, P06, P07, P08}
R = {P01, P02, P03, P04, P06, P07, P08, P09}
M = {P01, P02, P03, P04, P06, P07, P08}
S = {P05}
X = {P09}
```

Kết quả: dự kiến 8, thực nhận 8, nhưng chỉ khớp 7. Có một kiện thiếu và một kiện thừa. Bàn giao đến được đóng có chênh lệch theo chính sách mẫu; bảy kiện khớp được chấp nhận đi tiếp, P09 có hồ sơ nhận thực tế ngoại lệ và người quản lý tại H, P05 có hồ sơ thiếu liên kết chuyến T-AH.

Không được dùng P09 thế chỗ P05. Nếu tìm thấy P05 sau đó, cần một sự kiện xác minh mới và cập nhật hồ sơ thiếu, chứ không đổi mã P09 thành P05 để xóa chênh lệch.

### 7.3. Lập bảng kê đi theo hàng thực tế

Điều phối cho phép T-HC xuất bốn kiện đã sẵn sàng, thay vì chờ P05. Bảng kê đi dự kiến được điều chỉnh có kiểm soát và giữ lại lịch sử. Bảng kê xuất cuối được ký nhận như sau:

| Chuyến đi | Tập thực đi đã xác nhận | Phần chưa đi so với kế hoạch | Xử lý |
|---|---|---|---|
| T-HC / V2 | P01, P02, P03, P04 | P05 | Giữ liên kết hồ sơ thiếu, chưa tạo bằng chứng vận chuyển P05 trên V2 |
| T-HD / V3 | P06, P07, P08 | Không có | Xuất đủ theo kế hoạch |
| Không có chuyến đi | P09 đang tại H | Chưa xác minh tuyến | Giữ khu ngoại lệ và chờ quyết định |

Sau khi hai chuyến đã rời H:

```text
Hàng thực nhận vào phạm vi H = 8 kiện
Hàng thực xuất khỏi H       = 4 + 3 = 7 kiện
Hàng vật lý còn tại H       = 0 + 8 - 7 = 1 kiện, chính là P09
```

P05 không phải hàng tồn vật lý đã xác minh tại H. Nó là một kiện dự kiến còn thiếu. Màn hình điều tra phải thấy nghĩa vụ đối soát P05 nhưng báo cáo tồn vật lý tại H không được tự cộng P05 vào tồn khả dụng.

### 7.4. Điều gì xảy ra khi P03 bị quét hai lần?

Giả sử P03 được quét xếp hai lần vào cùng T-HC trước khi xe chạy. Danh sách thực đi vẫn chỉ có bốn mã kiện duy nhất. Nhật ký có thể có hai thao tác quét, nhưng chỉ một lần xếp có hiệu lực cho P03. Tổng thực xuất vẫn là bảy kiện, không phải tám.

Nếu lần quét thứ hai nhắm sang T-HD thì không coi đó là quét trùng vô hại: đây là xung đột chuyến đi cần chặn và kiểm tra. Không được cho P03 xuất hiện hợp lệ trên cả V2 và V3.

### 7.5. Hồ sơ đầu ra và lý do thiết kế

Bộ sản phẩm BA hoàn chỉnh của ca này gồm bảng đối soát ở mục 7.2, bảng kê thực đi ở mục 7.3 và quy tắc kết thúc dưới đây. Các mã hồ sơ trong bảng là định danh minh họa của cùng ca, không thay thế chứng từ nguồn.

| Thành phần đầu ra | Nội dung đã chốt sau khi hai chuyến rời H | Điều kiện nghiệm thu |
|---|---|---|
| Bàn giao đến gắn `BK-AH-01` phiên bản 1 | Khớp P01–P04, P06–P08; thiếu P05; thừa P09; đóng có chênh lệch | Bên nhận chỉ chấp nhận bảy kiện khớp để đi tiếp; giữ bảng kê gốc và danh sách đối soát |
| Hồ sơ thiếu `CL-P05` | P05 chưa được xác minh đến H; liên kết T-AH và bảng kê nguồn; chủ xử lý là đầu mối đối soát chuyến đến | Không tạo tồn H, không tạo xác nhận xếp V2; hồ sơ còn mở để xác minh với bên giao |
| Hồ sơ thừa `CL-P09` | P09 ở khu ngoại lệ H; có người quản lý thực tế, chưa xác nhận nguồn và tuyến | Không thay mã thành P05; chưa được phân vào tập thực đi; trách nhiệm tranh chấp được xử lý riêng |
| Bàn giao đi T-HC / V2 | Chốt P01–P04, bốn kiện; giữ dấu vết kế hoạch P05 chưa đi và phê duyệt xuất một phần | Có bằng chứng xếp, người nhận chặng đi và bảng kê cuối đúng bốn mã |
| Bàn giao đi T-HD / V3 | Chốt P06–P08, ba kiện | Có bằng chứng xếp và xác nhận nhận đúng ba mã |
| Trạng thái cuối ca | Bảy kiện đang vận chuyển đúng chuyến; H còn P09; P05 còn nghĩa vụ đối soát thiếu | Không còn kiện nào đồng thời hợp lệ trên hai xe; đóng chuyến không đóng `CL-P05` hoặc `CL-P09` |

Bốn lựa chọn thiết kế quan trọng:

1. **Đối soát theo tập mã thay vì tổng:** tám kiện thực nhận không đồng nghĩa nhận đủ tám kiện dự kiến. Tách P05 và P09 giúp xác định đúng đối tượng cần tìm và vật thể phải giữ.
2. **Tách đóng bàn giao khỏi đóng chênh lệch:** bảy kiện đủ điều kiện được nối chuyến mà không ép sửa bảng kê gốc. Hai hồ sơ còn mở có chủ xử lý và hành động tiếp theo nên không mất trách nhiệm khi xe đã chạy.
3. **Chốt bảng kê đi theo bằng chứng thực xếp:** sự kiện xuất bến chỉ tác động đến P01–P04 trên V2 và P06–P08 trên V3. P05 không có hành trình giả; P09 không bị đẩy đi khi chưa rõ tuyến.
4. **Chống lặp theo ngữ cảnh:** quét lại P03 trong T-HC không tăng số lượng, còn quét sang T-HD là xung đột cần chặn. Cùng mã kiện nhưng khác chuyến không được đánh đồng với gửi lại cùng sự kiện.

Nhánh ngoại lệ sau ca: nếu tìm thấy P05 ở điểm A, cập nhật `CL-P05` bằng bằng chứng xác minh tại A và kế hoạch chuyến bổ sung; không hồi tố thành đã nhận tại H. Nếu P05 thực sự đến H sau đó, phải tạo lần nhận mới gắn hồ sơ cũ, rồi mới đánh giá điều kiện đi tiếp. Việc tìm thấy không tự làm hai bảng kê đã xuất trở thành đủ năm và ba kiện.

## 8. COD và chứng từ khi hàng đổi xe

Chuyển tải hàng không phải hoạt động thu tiền người nhận. Cần tách:

- Số tiền COD dự kiến gắn với phạm vi thu theo chính sách của vận đơn/đơn hàng.
- Sự kiện thu tiền thực tế ở lần giao hợp lệ.
- Công nợ và bàn giao tiền đã thu.
- Bàn giao hàng giữa kho, điểm trung chuyển và xe.

Ví dụ độc lập: vận đơn W-COD có hai kiện K21 và K22, tổng COD phải thu là 600.000 đồng theo quy tắc đã thỏa thuận. Hai kiện đi trên hai chuyến nối tiếp khác nhau không làm tổng COD thành 1.200.000 đồng. Việc K21 được chuyển xe cũng không tạo giao dịch đã thu 600.000 đồng.

Nếu chỉ một phần kiện được giao ở chặng cuối, số tiền phải thu khi giao một phần phải theo quy tắc được chấp thuận của dịch vụ. Không tự chia đều COD theo số kiện tại điểm chuyển tải. Bài học này chỉ yêu cầu giữ đúng liên kết và không làm sai nghĩa vụ thu hộ khi hàng bị tách chuyến.

Nếu doanh nghiệp đồng thời vận chuyển tiền đã thu hoặc chứng từ thu hộ giữa các điểm, phải có đối tượng bàn giao tiền/chứng từ và bảng kê riêng được kiểm soát. Không dùng bảng kê hàng để chứng minh tiền đã được bàn giao. Khi thấy lệch số tiền, đối chiếu giao dịch thu, phạm vi vận đơn, hoàn/điều chỉnh và các lần bàn giao tiền; không sửa COD của kiện chỉ để báo cáo hết lệch.

## 9. Chuyển phân tích thành quy tắc và tiêu chí nghiệm thu

### 9.1. Danh mục quy tắc cốt lõi

| Mã | Quy tắc nghiệp vụ | Bằng chứng để nghiệm thu |
|---|---|---|
| CT-01 | Xe đến không tự nhận mọi kiện trên bảng kê | Nhật ký chuyến có xe đến, nhưng kiện chưa quét/xác nhận chưa thành đã nhận |
| CT-02 | Nhận, xuất và chênh lệch phải truy đến mã kiện | Danh sách dự kiến, thực nhận, thực đi và hồ sơ chênh lệch đối chiếu được |
| CT-03 | Phân chuyến không làm đổi vị trí vật lý | Kiện phân T-HC nhưng chưa xếp vẫn ở ô chờ H |
| CT-04 | Một kiện không có hai quan hệ đang trên xe hợp lệ đồng thời | Lần xác nhận thứ hai có xung đột, không tăng tồn xe đích |
| CT-05 | Quét gửi lại không nhân đôi tác động | Gửi cùng sự kiện nhiều lần vẫn chỉ có một kết quả nhận/xếp |
| CT-06 | Xuất một phần phải giữ phần chưa đi và lý do | Bảng kê cuối, lịch sử thay đổi, danh sách còn lại và phê duyệt nếu cần |
| CT-07 | Sự kiện muộn không tự làm lùi trạng thái hiện tại | Nhật ký giữ hai thời điểm; kết quả hợp lệ hoặc chờ xác minh có lý do |
| CT-08 | Sửa sai không xóa lịch sử bàn giao đã xác nhận | Có sự kiện điều chỉnh, liên kết bản gốc, người thực hiện và bằng chứng |
| CT-09 | Chuyển xe không tạo lần giao cuối hoặc thu COD | Số lần giao và sổ giao dịch thu tiền không tăng do bàn giao trung chuyển |
| CT-10 | Chỉ người có quyền mới được bỏ chặn/đóng chênh lệch theo quy trình | Nhật ký phê duyệt, phạm vi quyền và lý do được lưu |

Các quy tắc này cần được cụ thể hóa theo chính sách thực tế. Đặc biệt phải chốt việc kiện ngoại lệ nào được đi tiếp, ai được xác nhận nhận một phần, điều kiện xuất bến ngoại tuyến và bằng chứng bắt buộc cho thay xe.

### 9.2. Các kịch bản nghiệm thu quan trọng

**Kịch bản A — Đủ tổng nhưng sai thành phần**

- Cho bảng kê dự kiến P01–P08 và thực nhận như ví dụ ở trên.
- Khi hoàn tất đối soát nhận.
- Thì kết quả phải là 7 khớp, thiếu P05, thừa P09; không được báo nhận đủ chỉ vì hai tổng đều bằng 8.

**Kịch bản B — Nhận một phần rồi xuất một phần**

- Cho bảy kiện khớp đã được chấp nhận tại H, P05 vẫn thiếu và P09 chưa được phép đi tiếp.
- Khi xác nhận bảng kê T-HC với P01–P04 và T-HD với P06–P08 rồi xuất bến theo chính sách mẫu.
- Thì chỉ bảy kiện đó chuyển thành đang vận chuyển; P05 còn hồ sơ thiếu, P09 còn ở khu ngoại lệ H.

**Kịch bản C — Quét lại và gửi lại khi mạng chập chờn**

- Cho P03 đã có xác nhận xếp hợp lệ vào T-HC.
- Khi thiết bị gửi lại cùng mã sự kiện, hoặc người dùng quét lại P03 vào cùng phiên xếp.
- Thì không tăng số kiện thực đi, không tạo bàn giao kép; kết quả phản hồi nêu rõ đã ghi nhận hoặc thao tác trùng ngữ cảnh.

**Kịch bản D — Hai chuyến cùng yêu cầu một kiện**

- Cho P03 đã nằm trên T-HC và chưa có xác nhận dỡ.
- Khi cửa xếp khác xác nhận P03 vào T-HD.
- Thì hệ thống không chấp nhận hai vị trí trên xe đồng thời; hiển thị xung đột và yêu cầu xử lý đúng việc xếp/dỡ thực tế.

**Kịch bản E — Quét ngoại tuyến đến sau khi chuyến đã chạy**

- Cho sự kiện quét xếp có thời điểm phát sinh trước xuất bến nhưng đến máy chủ sau xuất bến.
- Khi đồng bộ.
- Thì hệ thống kiểm tra chuỗi bàn giao và bằng chứng dự phòng theo chính sách; chỉ bổ sung lịch sử khi hợp lệ, không tự sửa bảng kê đã ký hoặc kéo kiện về trạng thái trước đó. Nếu chưa xác minh được, phát sinh ngoại lệ có chủ xử lý.

**Kịch bản F — Chuyển trực tiếp và thay phương tiện một phần**

- Cho một chuyến cần chuyển sáu kiện sang xe mới, nhưng mới xác nhận chuyển được bốn.
- Khi hoàn tất phần đã chuyển.
- Thì bốn kiện có chuỗi ra xe cũ/vào xe mới và bên giữ hàng tương ứng; hai kiện còn lại vẫn nằm ở xe cũ hoặc vị trí đã xác minh khác. Không đổi phương tiện cho cả sáu kiện chỉ từ thao tác cập nhật chuyến.

**Kịch bản G — Chuyển tải vận đơn COD nhiều kiện**

- Cho W-COD gồm K21, K22 với tổng COD 600.000 đồng và chưa có lần giao cuối thu tiền.
- Khi hai kiện được chuyển sang hai chuyến khác nhau.
- Thì tổng nghĩa vụ COD vẫn là 600.000 đồng theo phạm vi quy định; không có giao dịch thu tiền mới và không tăng số lần giao cuối.

### 9.3. Thông tin vận hành cần nhìn thấy

Bảng điều hành nên hỗ trợ theo dõi ít nhất:

- Kiện đang chờ nhận, chờ chuyến, đã xếp nhưng chưa xuất và đang ngoại lệ.
- Chênh lệch theo chuyến đến: khớp, thiếu, thừa, chưa định danh.
- Chênh lệch theo chuyến đi: dự kiến, thực xếp, đã dỡ lại và thực đi.
- Thời gian lưu tại điểm tính từ mốc được định nghĩa rõ đến khi thực xuất; kiện chưa xuất vẫn tiếp tục được theo dõi tuổi tồn.
- Kiện lỡ chuyến nối tiếp và ảnh hưởng đến cam kết dịch vụ.
- Sự kiện chưa đồng bộ, bị từ chối hoặc có xung đột.
- Hồ sơ chênh lệch còn mở, tuổi hồ sơ và người chịu trách nhiệm.

Chỉ tiêu “tỷ lệ thiếu” cần quy định mẫu số là số kiện dự kiến của bảng kê nào, xử lý kiện được rút hợp lệ ra sao và chốt theo thời điểm nào. Chỉ tiêu “thời gian lưu trung bình” phải nêu tập kiện đã xuất, đồng thời có báo cáo riêng cho kiện vẫn đang nằm chờ; nếu bỏ nhóm chưa xuất, số trung bình có thể đẹp lên trong khi hàng đang ùn lại.

## Lỗi thường gặp và cách sửa

| # | Biểu hiện / cách làm sai | Nguyên nhân / hệ quả thực tế | Cách sửa cụ thể |
|---|---|---|---|
| 1 | Dự kiến 8, thực đếm 8 nên ký nhận đủ | Chỉ so tổng, làm kiện thiếu bị bù bởi kiện thừa và mất đầu mối truy trách nhiệm | So hai tập mã theo cùng phiên bản bảng kê; ca P01–P09 phải ghi 7 khớp, thiếu P05, thừa P09 |
| 2 | Phân kiện vào T-HC rồi hiển thị ngay “trên V2” | Nhầm kế hoạch với hiện diện vật lý; vận hành tìm hàng sai vị trí và có thể xuất kiện chưa xếp | Giữ vị trí H cho tới bằng chứng xếp hợp lệ; tách phân chuyến, xếp, nhận trách nhiệm và xe rời điểm |
| 3 | Đổi biển số ở đầu chuyến rồi áp xe mới cho mọi kiện trong lịch sử | Thiếu danh sách thực chuyển; kiện chưa chuyển cũng bị ghi sang xe mới, không truy được bên giữ | Ghi đoạn hiệu lực xe, danh sách ra xe cũ/vào xe mới và xác nhận hai bên; chỉ cập nhật các kiện đã chuyển |
| 4 | Cộng mọi lượt quét hoặc khóa chống trùng chỉ bằng mã kiện | Cách thứ nhất tạo tồn ảo; cách thứ hai chặn cả lần quét hợp lệ ở chặng tiếp theo | Cùng mã sự kiện chỉ một tác động; quét lại xét hành động và phiên/chuyến, nhưng giữ được sự kiện nhận rồi xếp của cùng kiện |
| 5 | Áp sự kiện đến máy chủ sau cùng làm trạng thái hiện tại | Mất mạng hoặc lệch đồng hồ khiến xếp cũ ghi đè trạng thái đang vận chuyển; có thể thêm sai vào bảng kê đã ký | Lưu hai thời điểm và thứ tự cục bộ; kiểm tra chuỗi bàn giao, bằng chứng dự phòng; thiếu căn cứ thì mở xung đột, không sửa bảng kê tự động |
| 6 | Xóa dòng xếp khi kiện đã được dỡ xuống hoặc âm thầm sửa bảng kê đã ký | Xóa một dịch chuyển thật và làm mất bằng chứng bên từng giữ hàng | Giữ sự kiện xếp; thêm dỡ với vị trí nhận lại, người nhận và lý do; đối soát lại tập thực đi và lưu bản điều chỉnh có quyền phê duyệt |
| 7 | Dùng chữ ký tài xế như POD, hoặc nhân COD theo số xe chở kiện | Trộn bàn giao trung chuyển với giao cuối và thu tiền; sai số lần giao, nghĩa vụ thu và sổ tiền | Gắn chứng từ với đúng loại bàn giao; chỉ tạo POD/thu COD từ sự kiện giao cuối hợp lệ. W-COD đổi hai xe vẫn có tổng nghĩa vụ 600.000 đồng, chưa có giao dịch thu mới |

## Bài thực hành

Các bài dưới đây độc lập với nhau và với ca P01–P09; không cộng dồn số lượng, sự kiện hoặc tiền giữa các bài.

### Bài 1. Đối soát và tính tồn vật lý

Tại điểm H1, tồn đầu phạm vi bài bằng 0. Bảng kê đến phiên bản 1 có `A01, A02, A03, A04, A05`; tập đã dỡ và xác minh thực tế là `A01, A02, A03, A05, A06`. A06 chưa rõ nguồn nên giữ khu ngoại lệ. Bốn kiện khớp được chấp nhận; chuyến đi chỉ xếp, ký nhận và thực xuất `A01, A02, A05`. A03 chờ chuyến sau, A04 chưa tìm thấy.

**Yêu cầu đầu ra:** (a) liệt kê tập khớp, thiếu, thừa; (b) tính tập và số kiện vật lý còn H1 sau xuất; (c) ghi một câu trạng thái cho A04 để không nhầm với tồn tại điểm.

### Bài 2. Quét trùng và xung đột chuyến

Tại H2, Q01 và Q02 đã được nhận hợp lệ, đủ điều kiện và được phân vào T2/V2. Cả T2 và T3/V3 đang mở, nhưng chưa có quyết định đổi chuyến cho Q01. Nhật ký nhận theo thứ tự sau; mọi lần quét đều là hành động xếp, chưa có dỡ hoặc xuất bến:

| Lượt | Mã sự kiện | Kiện | Chuyến đích | Ngữ cảnh |
|---|---|---|---|---|
| 1 | E201 | Q01 | T2 | Lần gửi đầu, thao tác xếp hợp lệ |
| 2 | E201 | Q01 | T2 | Gửi lại nguyên sự kiện vì mất phản hồi |
| 3 | E202 | Q01 | T2 | Nhân viên quét lại, cùng phiên xếp |
| 4 | E203 | Q01 | T3 | Cửa khác yêu cầu xếp; Q01 chưa dỡ khỏi V2 |
| 5 | E204 | Q02 | T2 | Thao tác xếp hợp lệ |

**Yêu cầu đầu ra:** lập bảng kết quả cho năm lượt, nêu tác động tăng số kiện trên xe và phản hồi; chốt tập kiện hợp lệ trên V2/V3. Giải thích vì sao không thể bỏ mọi sự kiện có cùng mã kiện Q01.

### Bài 3. Quét ngoại tuyến đến sau xuất bến

Tại H3, K31 và K32 đã được nhận hợp lệ. Thiết bị ghi L301 xếp K31 lên T31/V31 lúc 10:10 và L302 xếp K32 lên cùng chuyến lúc 10:12; cả hai chỉ đến máy chủ lúc 10:35. Xe thực rời điểm lúc 10:20, sự kiện rời điểm đến máy chủ lúc 10:21. Bảng kê cuối đã ký chỉ có K31. K31 có xác nhận song phương và bằng chứng xếp trong hồ sơ dự phòng; K32 không có hai bằng chứng này và chưa có xác minh vị trí sau lần quét ngoại tuyến. Chính sách mẫu cho phép xuất bến dự phòng bằng bảng kê đã ký cùng xác nhận song phương; một dấu thời gian trên thiết bị không đủ chứng minh hàng đã đi.

**Yêu cầu đầu ra:** (a) quyết định xử lý L301 và trạng thái K31; (b) quyết định xử lý L302, phạm vi bảng kê và thông tin vị trí K32 được phép khẳng định; (c) liệt kê ít nhất ba thông tin/bằng chứng cần giữ hoặc bổ sung để xử lý xung đột. Không giả định đã tìm thấy K32.

### Bài 4. Thiết kế thay xe một phần và bảo toàn COD

Tại H4, chuyến T40 dùng V40 đang giữ bốn kiện R01–R04 theo bàn giao hợp lệ. Do phải đổi phương tiện, R01–R03 đã có xác nhận dỡ V40 và nhận lên V41 tại H4; R04 được xác minh vẫn ở V40. Bản dự thảo bảng kê V41 đang ghi nhầm cả bốn kiện, chưa ký và V41 chưa rời điểm. Chính sách cho phép V41 đi với ba kiện nếu điều phối có quyền phê duyệt phần còn lại và tài xế ký đúng bảng kê cuối. V40 tiếp tục giữ R04 chờ phương án sau, không tự cho R04 đi trên V41.

R01, R02 thuộc W40 có tổng COD 400.000 đồng, chưa thu khoản nào và chưa có lần giao cho người nhận cuối; R03, R04 không thu COD. Việc thay xe không phải lần giao cuối và không kèm bàn giao tiền.

**Yêu cầu đầu ra:** lập bảng kiện theo xe sau chuyển, đề xuất ít nhất năm quy tắc kiểm soát và bốn tiêu chí Cho–Khi–Thì. Các tiêu chí phải phủ chặn xuất bến khi bảng kê dự thảo sai, xuất một phần có quyền phê duyệt, lịch sử bàn giao và COD/số lần giao. Nêu tổng COD còn phải thu cùng số tiền đã thu sau chuyển tải.

<details>
<summary>Đáp án gợi ý cho Bài thực hành 1–4</summary>

### Đáp án Bài 1

- Khớp: `{A01, A02, A03, A05}`; thiếu: `{A04}`; thừa: `{A06}`. Dự kiến và thực nhận cùng bằng 5 nhưng chỉ có 4 mã khớp, nên không được đóng nhận đủ.
- Thực xuất là `{A01, A02, A05}`; còn H1 là `{A03, A06}`, tổng `0 + 5 - 3 = 2` kiện. A03 chờ chuyến sau, A06 ở khu ngoại lệ; cả hai đều có bằng chứng hiện diện.
- A04: “Dự kiến đến nhưng chưa xác minh thực nhận tại H1; hồ sơ thiếu còn mở”. Không cộng A04 vào tồn vật lý hoặc tồn khả dụng vì chưa có bằng chứng kiện đến H1.

### Đáp án Bài 2

| Lượt | Kết quả và phản hồi | Thay đổi số kiện hợp lệ trên xe |
|---|---|---|
| 1 | Chấp nhận E201, Q01 đã xếp T2/V2 | V2 tăng 1 |
| 2 | Trả kết quả E201 đã xử lý, không tạo xác nhận mới | Không đổi |
| 3 | Ghi dấu vết quét lại cùng phiên, báo đã xếp; không tạo quan hệ xếp thứ hai | Không đổi |
| 4 | Từ chối/xử lý xung đột theo chính sách có chặn: Q01 vẫn trên V2 và chưa được đổi chuyến | V3 không tăng; V2 không giảm |
| 5 | Chấp nhận E204, Q02 đã xếp T2/V2 | V2 tăng 1 |

Kết thúc: V2 có `{Q01, Q02}`, V3 không có kiện nào từ bài này. Không khóa mọi sự kiện của Q01 vì kiện vẫn cần sự kiện dỡ, nhận ở điểm sau hoặc xếp ở chặng mới; chỉ chống tác động lặp trong cùng ngữ cảnh. E203 là xung đột vị trí/chuyến chứ không phải bản gửi lại E201.

### Đáp án Bài 3

1. L301 được kiểm tra với bảng kê và hồ sơ dự phòng; theo dữ kiện đã đủ bằng chứng, có thể bổ sung mốc xếp trước xuất bến. K31 vẫn “đang vận chuyển trên T31/V31”, không lùi về “đã xếp”, vì sự kiện đến muộn mô tả bước đã xảy ra trước đó.
2. L302 vào hàng chờ xác minh, không tự thêm K32 vào bảng kê đã ký chỉ có K31 và chưa xác nhận K32 đang trên V31. Hiển thị vị trí xác minh gần nhất tại H3 cùng quan sát xếp ngoại tuyến đang tranh lệch; không khẳng định chắc K32 hiện còn H3 hoặc đã đi nếu chưa kiểm tra thực tế.
3. Giữ mã sự kiện, thời điểm phát sinh và nhận máy chủ, thứ tự cục bộ/thiết bị, phiên T31, người thao tác, bảng kê đã ký và chứng từ dự phòng. Bổ sung kiểm tra thực tế xe/điểm cùng xác nhận của các bên, bằng chứng về sai lệch đồng hồ nếu có; hồ sơ xung đột phải có chủ xử lý. Các thông tin này giúp phân biệt sự kiện đến muộn hợp lệ với quét sai mà không sửa lịch sử tùy tiện.

### Đáp án Bài 4

| Xe | Tập kiện sau chuyển đã được xác nhận | Bàn giao / giới hạn |
|---|---|---|
| V41 | R01, R02, R03 | Có các cặp dỡ V40/nhận V41; chỉ được xuất khi bảng kê cuối đúng ba kiện được ký và phần chưa đi được phê duyệt |
| V40 | R04 | Giữ vị trí và bên giữ hàng cũ cho R04; chờ quyết định riêng, không đổi cả bốn kiện theo đầu chuyến |

Năm quy tắc tối thiểu:

1. Một kiện chỉ có một quan hệ đang trên xe hợp lệ; chuyển xe phải liên kết xác nhận ra xe nguồn và vào xe đích.
2. Bảng kê cuối V41 là R01–R03 theo thực chuyển; bản dự thảo sai và lý do sửa được lưu, không biến thành lịch sử đã chở R04.
3. Chặn xuất bến khi bảng kê còn sai, thiếu phê duyệt phần R04 hoặc thiếu chữ ký nhận đúng danh sách; quyền phê duyệt phải được kiểm tra.
4. R04 giữ riêng vị trí V40, bên chịu trách nhiệm và hành động tiếp theo; việc V41 rời điểm không đóng phần còn lại.
5. Không tạo lần giao cuối, POD hoặc giao dịch thu tiền từ thao tác đổi xe; W40 giữ nguyên tổng COD theo vận đơn, không sao chép nghĩa vụ vào mỗi xe.

Bốn tiêu chí nghiệm thu mẫu:

1. **Cho** V41 chỉ có bằng chứng nhận R01–R03 nhưng dự thảo chứa R04; **Khi** yêu cầu xuất bến; **Thì** chặn, chỉ rõ R04 không có bằng chứng xếp và yêu cầu đối soát, không tự tạo xác nhận cho R04.
2. **Cho** bảng kê cuối chỉ có R01–R03, điều phối có quyền đã phê duyệt R04 chờ lại và tài xế ký đúng danh sách; **Khi** xác nhận xuất bến V41; **Thì** chỉ R01–R03 chuyển sang đang vận chuyển trên V41, R04 còn trên V40 với hồ sơ xử lý riêng.
3. **Cho** ba kiện đã được chuyển thật; **Khi** tra lịch sử từng kiện; **Thì** thấy bàn giao ban đầu V40, cặp dỡ/nhận tại H4, người xác nhận, chứng từ và bản điều chỉnh; không có thời đoạn hợp lệ đồng thời trên cả hai xe.
4. **Cho** W40 chưa giao cuối và chưa thu tiền; **Khi** hoàn tất thay xe; **Thì** tổng COD còn phải thu là 400.000 đồng, đã thu 0 đồng, số lần giao cuối phát sinh trong bài là 0; không tạo POD hay bàn giao tiền. Tiền không tăng theo số kiện hoặc số xe vì chuyển tải chỉ thay bên giữ hàng trên chặng vận chuyển.

</details>

## Câu hỏi tự kiểm tra

Dùng đúng dữ kiện tám kiện dự kiến trong mục 7, không bổ sung giả định rằng P05 đã được tìm thấy:

Câu 4 và 5 là hai nhánh giả định độc lập để kiểm tra cách xử lý phát sinh; không cộng dồn các thay đổi này vào kết quả ca gốc hoặc vào nhau.

1. Vì sao chênh lệch số lượng tổng bằng 0 vẫn chưa đủ để đóng nhận đủ?
2. Sau khi T-HC và T-HD rời H theo danh sách thực đi, có bao nhiêu kiện vật lý còn tại H, mã nào và trạng thái xử lý gì?
3. Điều gì sai nếu P05 được tự động chuyển thành “đang vận chuyển trên V2” khi V2 xuất bến?
4. Nếu P09 chỉ được phát hiện sau khi bảng kê đến đã đóng, cần thêm dấu vết nào thay vì sửa lặng lẽ phiên bản bảng kê gốc?
5. Nếu P03 đã xếp V2 nhưng thực tế được dỡ xuống trước xuất bến, những thông tin nào cần điều chỉnh và những thông tin nào phải giữ nguyên trong lịch sử?

<details>
<summary>Đáp án gợi ý cho Câu hỏi tự kiểm tra 1–5</summary>

1. So tập mã thấy thiếu P05 và thừa P09. Hai sai lệch không bù trừ được trách nhiệm của nhau.
2. Còn một kiện là P09 ở khu ngoại lệ H; nguồn và tuyến của nó đang chờ xác minh. P05 là nghĩa vụ đối soát thiếu, không phải tồn vật lý đã nhận tại H.
3. Không có bằng chứng P05 được nhận/xếp và nó không thuộc bảng kê thực đi đã chốt. Tự chuyển trạng thái sẽ tạo một hành trình không có thật.
4. Cần ghi nhận phát hiện thực tế với thời gian, người xác nhận, vị trí, nguồn bàn giao nếu xác minh được, hồ sơ chênh lệch và liên kết điều chỉnh có kiểm soát. Giữ nguyên bản gốc đã ký và lịch sử các phiên bản.
5. Cần sự kiện dỡ, vị trí và người nhận lại, loại P03 khỏi tập thực đi của V2, đối soát lại bảng kê và trách nhiệm bàn giao liên quan. Giữ sự kiện xếp ban đầu vì đó là việc thật đã xảy ra; không xóa để tạo cảm giác kiện chưa từng lên xe. Khi đó các tổng của mục 7 phải tính lại theo thực tế mới, không dùng nguyên kết quả bảy kiện thực xuất.

</details>

## Checklist nghiệm thu

- [ ] Mỗi dòng hàng truy được mã kiện, vận đơn, chuyến, phương tiện theo đoạn hiệu lực, bảng kê có phiên bản và bàn giao liên quan; không dùng biển số thay mã chuyến.
- [ ] Sự kiện xe đến không tự xác nhận nhận hàng; phân chuyến không tự đổi vị trí thành trên xe; xuất bến chỉ tác động tới tập thực đi đã xác nhận.
- [ ] Đối soát được cả tập khớp, thiếu, thừa và hàng chưa định danh; ca có tổng bằng nhau nhưng sai thành phần vẫn phát sinh chênh lệch.
- [ ] Nhận/xuất một phần giữ đúng tập đã nhận, tập đã đi và phần còn lại; hồ sơ thiếu có chủ xử lý, hành động tiếp và không bị đóng theo chuyến.
- [ ] Một kiện không có hai quan hệ đang trên xe hợp lệ đồng thời; thay xe một phần giữ được xe nguồn, xe đích và bên giữ của phần chưa chuyển.
- [ ] Gửi lại cùng mã sự kiện và quét lại cùng kiện trong cùng phiên không tăng số lượng hoặc tạo bàn giao kép; lần quét hợp lệ ở chặng sau vẫn được xử lý.
- [ ] Quét ngoại tuyến phân biệt đã lưu, đã gửi, đã chấp nhận và xung đột; chính sách xuất bến dự phòng có phạm vi hàng, người chịu trách nhiệm và bằng chứng kiểm chứng được.
- [ ] Sự kiện đến muộn lưu cả hai thời điểm và ngữ cảnh; không làm lùi trạng thái hiện tại hoặc tự thêm kiện thiếu bằng chứng vào bảng kê đã ký.
- [ ] Hủy xác nhận sai khác với dỡ hàng thật; mọi hiệu chỉnh đã xác nhận có liên kết bản gốc, lý do và quyền phê duyệt, không xóa dấu vết vật lý.
- [ ] Tồn tại điểm và tồn trên xe được tính theo tập mã cùng phạm vi kiểm kê; kiện dự kiến thiếu không bị cộng thành tồn vật lý tại điểm.
- [ ] Chứng từ bàn giao trung chuyển không bị gán thành POD; đổi xe/tách chuyến không tạo lần giao cuối, giao dịch thu mới hay nhân đôi COD; lệch tiền được đối chiếu bằng bảng kê tiền riêng.
- [ ] Chỉ người có quyền mới được nhận ngoại lệ, bỏ chặn hoặc duyệt xuất một phần; nghiệm thu kiểm tra cả trường hợp thiếu quyền và thiếu bằng chứng.

## Kết luận

Kiểm soát chuyển tải là quản lý một chuỗi hiện diện và bàn giao có bằng chứng ở cấp kiện qua từng chuyến, từng xe. Kế hoạch không thay thế xác minh vật lý; số tổng không thay thế tập mã; xe đến hay xe rời điểm không thay thế xác nhận cho từng kiện. Mô hình tốt phải giữ được cả hàng đi đúng, phần chưa đi và chênh lệch còn mở, kể cả khi nhận một phần, quét trùng, mất kết nối hoặc đổi phương tiện. Nhờ vậy, vận hành biết hàng đang ở đâu, ai đang xử lý và cần làm gì tiếp theo mà không làm sai trạng thái giao hàng hay nghĩa vụ thu hộ.

## Tài liệu tham khảo

1. [GS1 — EPCIS và Core Business Vocabulary (CBV)](https://www.gs1.org/standards/epcis)
   Tra cách mô tả sự kiện nhìn thấy hàng, thời gian, địa điểm, bước nghiệp vụ và trạng thái để chuẩn hóa nhật ký nhận/xếp/bàn giao giữa các bên; không thay chính sách xác nhận trách nhiệm của doanh nghiệp.
2. [GS1 — Serial Shipping Container Code (SSCC)](https://www.gs1.org/standards/id-keys/sscc)
   Tra định danh đơn vị logistics như bao, pallet hoặc lồng và liên kết dữ liệu đơn vị vận chuyển; dùng khi phân tích nhận theo đơn vị gom, không mặc định mọi mã kiện nội bộ đều là SSCC.
3. [UNECE / UN/CEFACT — UN/EDIFACT, thông điệp IFTSTA (International multimodal status report)](https://unece.org/trade/uncefact)
   Từ cổng chính thức, tra danh mục UN/EDIFACT và thông điệp IFTSTA để tham khảo cấu trúc báo trạng thái vận chuyển, chuyến, địa điểm và các tham chiếu chứng từ khi hàng qua nhiều chặng; đây không phải quy tắc tự động đóng chênh lệch.
