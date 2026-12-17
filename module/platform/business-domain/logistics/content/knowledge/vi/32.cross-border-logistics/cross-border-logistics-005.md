# Bàn giao hàng giữa kho gom, đơn vị vận tải và điểm tiếp nhận tại nước đến

> **Trọng tâm bài học:** xác định kiện nào thực sự được kho gom, đơn vị vận tải và điểm đích bàn giao có xác nhận, dựa trên đúng phiên bản bảng kê và bằng chứng từng kiện. **Nguyên tắc cốt lõi:** chỉ chuyển bên quản lý cho phần được xác nhận hợp lệ; quét trùng, dữ liệu đến muộn và chênh lệch COD không được làm sai lịch sử bàn giao.

## Mục tiêu học tập

- Phân biệt đơn hàng, kiện hàng, vận đơn, lượt bàn giao và lần giao cuối để chọn đúng cấp lưu kết quả.
- Thiết kế bộ dữ liệu bàn giao gắn bảng kê có phiên bản, quyền xác nhận và bằng chứng theo kiện.
- Tính số kiện đã nhận quản lý, số kiện đủ điều kiện xử lý tiếp và phần còn chênh lệch mà không bù trừ sai danh tính.
- Xác định cách xử lý quét trùng, cập nhật sai thứ tự và đồng bộ ngoại tuyến mà không tạo tác dụng kép.
- Viết tiêu chí nghiệm thu cho bàn giao một phần, nhận bảo lưu và lệch COD dựa trên sự thật giao nhận.

## Bối cảnh và phạm vi bài học

Một lô hàng đã rời kho gom không có nghĩa điểm tiếp nhận tại nước đến đã nhận đủ hàng. Tương tự, việc xe đến cổng kho, vận đơn được cập nhật hoặc chứng từ được gửi trước không thay thế xác nhận bàn giao từng kiện. Khi phân tích luồng xuyên biên giới, BA phải làm rõ ba câu hỏi: **kiện nào đã được giao nhận, ai xác nhận và căn cứ nào cho phép chuyển trạng thái**.

Bài học tập trung vào hai ranh giới vận hành:

1. Kho gom bàn giao kiện cho đơn vị vận tải được chỉ định.
2. Đơn vị vận tải bàn giao kiện cho điểm tiếp nhận tại nước đến.

Sau bài này, người học cần thiết kế được bộ dữ liệu bàn giao, điều kiện chuyển trạng thái, cách đối soát chênh lệch và tiêu chí nghiệm thu cho cả hai ranh giới. Ví dụ chỉ dùng hàng thông thường, trơ, không nguy hiểm, không có tính sinh học; các bên tham gia và việc bàn giao đều được ủy quyền hợp lệ. Không đề cập né tránh kiểm tra, che giấu hàng hoặc làm sai thông tin chứng từ.

Các mã trạng thái, thời hạn, mức sai lệch và điều kiện nhận hàng trong bài là **quy ước vận hành giả định để học cách phân tích**, không phải quy định pháp luật, điều kiện vận tải chung hoặc tiêu chuẩn bắt buộc cho một quốc gia. Khi triển khai thật, BA cần lấy chính sách đã được phê duyệt của tuyến và dịch vụ làm đầu vào, thay vì tự suy ra từ ví dụ.

## 1. Xác định đúng đối tượng được bàn giao

### 1.1. Không dùng một mã để đại diện cho mọi thứ

| Đối tượng | Ý nghĩa trong luồng bàn giao | Điểm BA cần phân biệt |
|---|---|---|
| Đơn hàng | Yêu cầu thương mại hoặc yêu cầu thực hiện dịch vụ của khách hàng | Một đơn có thể chia thành nhiều kiện và chưa hoàn thành dù một kiện đã được tiếp nhận |
| Kiện hàng | Đơn vị vật lý được đóng gói, gắn mã và kiểm đếm tại điểm bàn giao | Là đơn vị chính để xác định nhận đủ, nhận thiếu, hư hỏng và truy vết |
| Vận đơn | Chứng từ hoặc bản ghi vận chuyển được các bên tham chiếu theo dịch vụ | Trong mô hình này có thể gắn nhiều kiện; quan hệ thực tế phải được xác minh với đối tác, không mặc định một vận đơn bằng một kiện |
| Lô bàn giao | Tập hợp các kiện dự kiến chuyển giao trong một hoạt động | Có thể chứa nhiều đơn hàng; không được dùng trạng thái lô để che khuất trạng thái từng kiện |
| Bảng kê bàn giao | Danh sách kiện và thông tin chốt cho một phiên bản bàn giao | Là căn cứ so sánh dự kiến với thực nhận, không phải bằng chứng tự thân rằng hàng đã được nhận |
| Lượt bàn giao | Một lần bên giao và bên nhận kiểm đếm, xác nhận chuyển giao tại một điểm | Phải có mã riêng, bên giao, bên nhận, địa điểm, thời điểm và kết quả theo kiện |
| Lần giao cuối | Một lần nhân viên giao nhận cố gắng giao cho người nhận cuối | Không phải lượt bàn giao giữa hai doanh nghiệp; cần bằng chứng giao hàng riêng nếu thành công |

Một đơn gồm ba kiện có thể nằm trên cùng vận đơn, nhưng chỉ hai kiện được kho đích tiếp nhận. Nếu hệ thống chỉ lưu `vận đơn = đã nhận`, bộ phận chăm sóc khách hàng có thể thông báo sai rằng cả đơn đã đến nơi. Mô hình phải giữ được kết quả ở mức kiện và tổng hợp lên đơn hoặc vận đơn theo quy tắc đã thống nhất.

### 1.2. Mã nội bộ và nhãn đối tác

Các bên có thể dùng mã khác nhau cho cùng một kiện. Cần duy trì bảng ánh xạ:

`mã kiện chuẩn ↔ mã nhãn đối tác ↔ đối tác cấp mã ↔ thời gian hiệu lực`.

Không ghi đè mã kiện chuẩn bằng nhãn mới. Khi đổi nhãn, cần giữ dấu vết mã cũ, lý do đổi và người xác nhận. Nếu chưa ánh xạ được một mã quét, kiện đó là **kiện chưa xác định trong lượt bàn giao**, không được tùy tiện ghép vào đơn có tên người nhận gần giống.

Nếu đóng lại hoặc tách kiện, BA cần một nghiệp vụ riêng để kết thúc đơn vị đóng gói cũ, tạo quan hệ với kiện mới và xác nhận lại số lượng. Không dùng thao tác đổi nhãn để làm biến mất việc thay đổi cấu trúc kiện.

## 2. Phân biệt chuyển hàng, chuyển thông tin và đối soát tiền

Có ba luồng liên quan nhưng không đồng nhất:

- **Luồng hàng:** kiện thực tế di chuyển, được kiểm đếm và được một bên nhận quản lý theo biên bản.
- **Luồng thông tin:** bảng kê, tham chiếu chứng từ, sự kiện quét mã, thông báo đến nơi và xác nhận tiếp nhận được truyền giữa các hệ thống.
- **Luồng tài chính:** cước, tiền thu hộ và khoản phải quyết toán được xác lập, thu, đối chiếu hoặc xử lý chênh lệch.

Một đối tác có thể nhận dữ liệu trước khi nhận hàng. Một khoản tiền có thể được đối chiếu sau khi hàng đã được giao. Vì vậy:

> Nhận dữ liệu không phải nhận kiện. Nhận kiện ở kho đích không phải giao thành công cho người nhận cuối. Giao hàng thành công không tự chứng minh tiền COD đã khớp.

Trạng thái xử lý chứng từ hoặc chấp thuận cho một bước tiếp theo, nếu dịch vụ có sử dụng, phải đến từ nguồn có thẩm quyền theo quy trình đã duyệt. Quét nhập kho không được tự tạo chấp thuận đó. Bài học không xác định chứng từ nào là bắt buộc hoặc ai được phép phê duyệt trong từng thị trường.

Tương tự, xác nhận bàn giao vật lý không tự quyết định quyền sở hữu hàng, thời điểm chuyển rủi ro theo hợp đồng hay trách nhiệm bồi thường pháp lý. BA cần tách **bên quản lý vận hành theo hồ sơ bàn giao** khỏi các vấn đề hợp đồng được bộ phận có thẩm quyền xác định.

## 3. Các bên và trách nhiệm tại ranh giới bàn giao

| Vai trò | Việc cần thực hiện | Bằng chứng hoặc đầu ra |
|---|---|---|
| Kho gom | Chuẩn bị đúng kiện, đối chiếu nhãn, chốt bảng kê, ghi tình trạng trước khi giao | Phiên bản bảng kê, danh sách kiện xuất, biên bản giao |
| Đại diện đơn vị vận tải tại nguồn | Kiểm tra quyền nhận, quét hoặc kiểm đếm, xác nhận các kiện chấp nhận và ngoại lệ | Xác nhận nhận hàng, danh sách không nhận, lý do và chứng cứ |
| Đơn vị điều phối vận tải | Theo dõi chặng, chuyển đúng dữ liệu cho điểm đến, xử lý chênh lệch giữa các mốc | Thông báo trước, nhật ký chặng, hồ sơ truy tìm |
| Điểm tiếp nhận tại nước đến | Đối chiếu bảng kê với kiện thực đến, xác nhận nhận thường hoặc nhận có bảo lưu | Kết quả tiếp nhận theo kiện, tình trạng kiện, vị trí lưu kho |
| Bộ phận xử lý ngoại lệ | Làm rõ thiếu, thừa, hư hỏng, sai nhãn hoặc xác nhận mâu thuẫn | Hồ sơ ngoại lệ, quyết định có căn cứ, liên kết chứng cứ |
| Bộ phận đối soát | Đối chiếu nghĩa vụ vận chuyển và tiền thu hộ theo dữ liệu đã chốt | Kết quả đối soát riêng, không sửa lịch sử bàn giao |

Quyền xác nhận phải gắn với tổ chức, điểm bàn giao và phạm vi được ủy quyền. Người lái xe đến đúng địa chỉ chưa đủ để tự động được nhận mọi lô hàng. Hệ thống phải có bước kiểm tra người hoặc tài khoản nhận theo quy trình đã thỏa thuận.

Trách nhiệm điều tra cũng phải rõ: ai mở hồ sơ khi thiếu kiện, ai cung cấp nhật ký quét nguồn, ai đối chiếu bằng chứng tại đích và ai được đóng hồ sơ. Không thiết kế một trạng thái `có vấn đề` mà không có người xử lý tiếp theo.

## 4. Luồng bàn giao tại kho gom

### 4.1. Chuẩn bị trước bàn giao

Kho gom cần xác định:

- Danh sách kiện hợp lệ cho đúng chuyến hoặc chặng vận tải.
- Mã kiện, số kiện dự kiến, số đo hoặc khối lượng nếu nghiệp vụ cần đối chiếu.
- Quan hệ đơn hàng, vận đơn và bảng kê.
- Đơn vị vận tải, điểm tiếp nhận dự kiến và phạm vi người được nhận.
- Tình trạng đóng gói, nhãn và các ghi nhận bất thường đã có.
- Điều kiện để được xuất hàng trong dịch vụ đang xét, dựa trên thông tin đã được xác minh.

Điểm chốt quan trọng là **phiên bản bảng kê**. Một bảng kê đã gửi đối tác không nên bị sửa âm thầm trong lúc người nhận đang kiểm đếm. Nếu phải thay đổi, tạo phiên bản mới hoặc bản điều chỉnh có liên kết với phiên bản cũ, rồi lấy xác nhận theo quy trình.

### 4.2. Kiểm đếm và xác nhận

Luồng cơ bản:

1. Mở lượt bàn giao với đúng bên giao, bên nhận và phiên bản bảng kê.
2. Quét mã từng kiện hoặc dùng phương thức kiểm đếm thay thế đã được cho phép.
3. Phân loại từng kiện: nhận bình thường, nhận có bảo lưu, không nhận hoặc chưa có kết quả.
4. Ghi chênh lệch so với bảng kê; bổ sung bằng chứng khi cần.
5. Hai bên xác nhận kết quả theo cơ chế đã thỏa thuận.
6. Chốt số kiện nhận thực tế, cập nhật bên quản lý và lưu biên bản.

Việc kho gom quét `xuất kho` chỉ là một phần bằng chứng. Nếu chưa có xác nhận nhận hàng hợp lệ của đơn vị vận tải, không được tự coi là đã chuyển giao hoàn tất. Có thể dùng trạng thái `chờ xác nhận bàn giao`, đồng thời giữ thông tin kiện đã được đưa ra khu vực giao để tránh xuất trùng.

### 4.3. Bàn giao một phần không phải sai dữ liệu

Giả sử dự kiến giao 20 kiện nhưng đơn vị vận tải chỉ nhận 18 kiện. Hệ thống cần thể hiện:

- 18 kiện nào đã chuyển giao và do ai xác nhận.
- Hai kiện nào chưa chuyển giao, lý do và vị trí xử lý tiếp.
- Lượt bàn giao là `đã chốt một phần`, không phải `đủ 20` hoặc `hủy toàn bộ`.
- Cách đưa hai kiện còn lại vào một lượt sau, có liên kết nhưng không sửa lại biên bản cũ.

Không được đánh dấu thiếu hai kiện là đã nhận chỉ để làm bảng kê khớp. Nếu thỏa thuận yêu cầu chỉ nhận nguyên lô, điều kiện nhận toàn bộ phải được mô hình hóa rõ; BA không tự áp dụng chính sách nhận một phần cho mọi tuyến.

### 4.4. Sơ đồ hai ranh giới bàn giao

```mermaid
flowchart TD
    A["Kho gom chốt bảng kê có phiên bản"] --> B["Kiểm tra quyền nhận và đối chiếu từng kiện tại nguồn"]
    B --> C{"Có xác nhận nhận hợp lệ của vận tải?"}
    C -->|Chưa| D["Giữ chờ xác nhận và xử lý kiện chưa bàn giao"]
    C -->|Có| E["Chuyển bên quản lý cho đúng các kiện được nhận"]
    E --> F["Gửi thông báo trước và bảng kê cho điểm đích"]
    F --> G["Điểm đích kiểm đếm thực tế theo kiện"]
    G --> H{"Kết quả đối chiếu từng kiện"}
    H -->|Nhận thường| I["Ghi nhận quản lý và xét điều kiện xử lý tiếp"]
    H -->|Nhận bảo lưu| J["Ghi nhận quản lý và giữ chờ kiểm tra"]
    H -->|Chưa thấy hoặc không nhận| K["Lưu ngoại lệ và bên quản lý gần nhất theo hồ sơ"]
    H -->|Ngoài bảng kê| L["Xác minh danh tính và quyền nhận riêng"]
    I --> M["Chốt biên bản theo kết quả thực tế"]
    J --> M
    K --> M
    L --> M
    M --> N["Theo dõi ngoại lệ đến quyết định có căn cứ"]
```

Sơ đồ áp dụng cho chính sách giả định cho phép nhận một phần và nhận bảo lưu. Nhánh thông báo trước chỉ chuyển dữ liệu, không tự tăng tồn tại điểm đích; nhánh ngoại lệ giữ riêng kiện thiếu và kiện ngoài bảng kê ngay cả khi tổng kiện quan sát bằng tổng dự kiến.

## 5. Luồng tiếp nhận tại nước đến

### 5.1. Thông báo trước và thực nhận là hai mốc

Điểm đích có thể nhận bảng kê trước khi hàng đến để chuẩn bị nhân sự, vị trí lưu và thiết bị. Khi đó hệ thống chỉ ghi `đã nhận thông tin trước`. Không tăng tồn khả dụng và không phát thông báo `hàng đã nhập kho đích` cho khách hàng.

Khi hàng đến:

1. Xác định đúng chặng, bên giao và phiên bản bảng kê được dùng đối chiếu.
2. Quét các kiện thực tế, nhận diện kiện ngoài danh sách hoặc mã chưa ánh xạ.
3. Ghi tình trạng bề ngoài và kết quả kiểm đếm theo phạm vi được phép kiểm tra.
4. Xác nhận các kiện nhận bình thường, nhận có bảo lưu hoặc không nhận.
5. Chốt phần chưa thấy và lập hồ sơ chênh lệch.
6. Chỉ đưa kiện đủ điều kiện vào luồng xử lý tiếp, như phân loại hoặc phân công giao cuối.

Đến cổng, dỡ hàng và hoàn tất tiếp nhận là các sự kiện khác nhau. Với dịch vụ cần phân biệt các mốc này để tính thời gian chờ, BA phải lưu riêng, không dùng một dấu thời gian `đến nơi` cho tất cả.

### 5.2. Nhận có bảo lưu phải có ý nghĩa cụ thể

Trong ví dụ bài học, hai bên được phép xác nhận nhận kiện có bao bì móp, đồng thời ghi bảo lưu tình trạng. Quy tắc giả định là:

- Điểm đích xác nhận đã nhận quản lý vật lý kiện đó.
- Tình trạng bất thường được giữ trong hồ sơ, không bị đổi thành `nguyên vẹn`.
- Kiện vào khu vực chờ kiểm tra, chưa sẵn sàng cho giao cuối.
- Việc nhận không đồng nghĩa xác nhận đủ chất lượng bên trong hoặc chốt trách nhiệm bồi thường.

Nếu bên nhận không chấp nhận kiện, phải ghi kết quả `không nhận` và xác định nơi kiện được giữ theo quy trình. Không được vừa ghi `không nhận` vừa âm thầm cộng kiện đó vào tồn sẵn sàng xử lý.

## 6. Bộ dữ liệu tối thiểu để có thể đối soát

### 6.1. Ở mức lượt bàn giao

| Nhóm dữ liệu | Trường điển hình | Vì sao cần |
|---|---|---|
| Định danh | Mã lượt bàn giao, mã chặng, mã lô, tham chiếu vận đơn | Tránh gộp nhầm các lần chuyển giao |
| Căn cứ dự kiến | Mã bảng kê, phiên bản, thời điểm chốt, danh sách kiện | Biết kết quả đang so với danh sách nào |
| Các bên | Bên giao, bên nhận, điểm giao, điểm nhận, người hoặc tài khoản được xác nhận | Xác định phạm vi và quyền xác nhận |
| Thời gian | Thời điểm nghiệp vụ, thời điểm ghi nhận hệ thống, múi giờ nguồn | Phân biệt trễ truyền dữ liệu với trễ vận hành |
| Kết quả | Số kiện dự kiến, nhận thường, nhận bảo lưu, không nhận, chưa thấy, ngoài bảng kê | Phân tích chênh lệch mà không đếm trùng |
| Bằng chứng | Tham chiếu biên bản, chữ ký hoặc xác nhận điện tử, ảnh khi cần | Có thể kiểm tra lại căn cứ kết luận |
| Xử lý tiếp | Hồ sơ ngoại lệ, người xử lý, hạn xử lý, quyết định đã duyệt | Không để chênh lệch mất dấu sau khi chốt lượt |

### 6.2. Ở mức kiện

Mỗi dòng cần có mã kiện chuẩn, mã nhãn quan sát được, đối tác cấp mã, lượt bàn giao, kết quả nhận, tình trạng quan sát, người kiểm tra, thời điểm và liên kết bằng chứng liên quan. Khối lượng, kích thước hoặc thông tin niêm phong chỉ đưa vào khi dịch vụ thực sự dùng để kiểm soát; không coi một trường được điền là bằng chứng hàng bên trong đầy đủ.

Bằng chứng nên gắn với đúng lượt và kiện. Một ảnh chung không đủ để khẳng định tất cả kiện đều có cùng tình trạng. Tài liệu có dữ liệu cá nhân chỉ hiển thị cho vai trò cần dùng; bảng kê vận hành giữa kho và vận tải không cần mặc định đưa toàn bộ thông tin người nhận cuối.

### 6.3. Công thức kiểm đếm

Với tập kiện dự kiến `E`, tại lúc chốt một lượt bàn giao, phân mỗi kiện trong `E` vào đúng một nhóm:

- `N`: nhận bình thường.
- `B`: nhận có bảo lưu.
- `R`: có kết quả không nhận.
- `M`: chưa thấy tại điểm nhận.
- `U`: đã quan sát nhưng kết quả tiếp nhận còn chờ quyết định.

Khi các nhóm không giao nhau:

`|E| = |N| + |B| + |R| + |M| + |U|`.

Số kiện đã được bên nhận chấp nhận quản lý là `|N| + |B|`, không phải tổng số lần quét. Kiện ngoài bảng kê thuộc tập `X` riêng, không cộng vào `E` để làm mất phần thiếu. Nếu cần nhận một kiện thuộc `X`, phải có đối chiếu, bổ sung được duyệt và kết quả tiếp nhận rõ ràng.

Một lượt có thể được chốt biên bản khi còn chênh lệch, nhưng phải mang trạng thái `đã chốt có ngoại lệ` và hồ sơ ngoại lệ vẫn mở. Chốt biên bản không có nghĩa mọi vấn đề đã được giải quyết.

## 7. Thiết kế trạng thái mà không đánh đồng các ý nghĩa

### 7.1. Tách ít nhất bốn chiều thông tin

| Chiều | Ví dụ giá trị | Không được suy ra |
|---|---|---|
| Tiến trình vận chuyển | Chờ giao vận tải, đang trên chặng, đã tiếp nhận tại đích | Không tự suy ra đã giao khách cuối |
| Bên quản lý theo xác nhận | Kho gom, đơn vị vận tải, điểm tiếp nhận | Không tự kết luận nơi vật lý hiện tại nếu kiện đang mất dấu |
| Tình trạng và khả năng xử lý | Bình thường, chờ kiểm tra, không nhận, đủ điều kiện xử lý tiếp | Không tự đổi thành đủ điều kiện chỉ vì đã quét nhập |
| Ngoại lệ và đối soát | Thiếu kiện đang xác minh, hư hỏng đang xử lý, COD lệch | Không tự hủy lịch sử giao nhận đã xác nhận |

Với kiện chưa thấy tại đích, nên diễn đạt `chưa có xác nhận nhận của điểm đích; bên quản lý gần nhất theo hồ sơ là đơn vị vận tải; vị trí hiện tại chưa xác minh`. Không hiển thị `đang nằm trên xe` nếu hệ thống chỉ biết lần bàn giao trước đó.

### 7.2. Quy tắc chuyển trạng thái gợi ý

| Sự kiện nghiệp vụ | Điều kiện cần | Hiệu lực được phép | Điều không được làm |
|---|---|---|---|
| Chốt bảng kê nguồn | Đúng chặng, danh sách và phiên bản được duyệt | Tạo tập dự kiến để kiểm đếm | Coi tất cả kiện là đã xuất |
| Kho nguồn ghi nhận đưa kiện ra bàn giao | Kiện hợp lệ, đúng lượt, chưa chuyển giao trùng | Ghi mốc chuẩn bị hoặc chờ xác nhận | Chuyển bên quản lý chỉ từ quét một phía |
| Vận tải xác nhận nhận kiện | Bên nhận có quyền, kiện đối chiếu được, bằng chứng hợp lệ theo thỏa thuận | Chuyển bên quản lý theo xác nhận cho các kiện được nhận | Chuyển luôn các kiện không được nhận |
| Có thông báo hàng đến | Nguồn gửi hợp lệ và đúng chặng | Ghi mốc đến hoặc thông báo trước tương ứng | Nhập tồn khả dụng cho toàn lô |
| Điểm đích nhận bình thường | Đúng kiện, đúng lượt, kết quả nhận hợp lệ | Ghi tiếp nhận, chuyển bên quản lý; đánh giá điều kiện xử lý tiếp | Tự tạo bằng chứng giao cuối |
| Điểm đích nhận có bảo lưu | Điều kiện nhận bảo lưu được cho phép, có tình trạng và chứng cứ | Ghi nhận quản lý, giữ cờ chờ kiểm tra | Xóa bất thường hoặc tự kết luận bên chịu bồi thường |
| Chốt danh sách chưa thấy | Đã kết thúc kiểm đếm theo quy trình và đối chiếu đúng bảng kê | Mở ngoại lệ cho kiện thiếu | Đổi kiện thiếu thành nhận thành công |
| Bổ sung xác nhận muộn | Có quan hệ với lượt/chặng và được kiểm tra tính nhất quán | Bổ sung lịch sử, tính lại kết quả bị ảnh hưởng | Ghi đè lịch sử bằng thời gian nhận dữ liệu cuối cùng |
| Điều chỉnh kết quả sai | Có quyền, lý do, tham chiếu bản ghi gốc và xử lý tác động phía sau | Tạo điều chỉnh có dấu vết | Xóa sự kiện gốc hoặc âm thầm trả trạng thái lùi |

Trạng thái tổng hợp phải diễn giải được. Ví dụ `lô đã tiếp nhận một phần: 3/4 kiện, trong đó 1 kiện chờ kiểm tra` tốt hơn nhãn `đã đến` không kèm số liệu.

## 8. Nhật ký sự kiện, quét trùng, sai thứ tự và mất kết nối

### 8.1. Một sự kiện cần đủ ngữ cảnh

Ví dụ rút gọn sau biểu diễn một kiện được nhận có bảo lưu. Đây là thông điệp nghiệp vụ minh họa, không phải đặc tả tích hợp bắt buộc:

```json
{
  "event_id": "EV-BG02-K03-01",
  "event_type": "PACKAGE_ACCEPTED_WITH_RESERVATION",
  "handover_id": "BG-02",
  "leg_id": "CHANG-02",
  "manifest_id": "BK-81",
  "manifest_version": 1,
  "package_id": "K03",
  "source_party": "VAN-TAI-C",
  "receiving_party": "KHO-DICH-D",
  "occurred_at": "2025-05-15T10:20:00+08:00",
  "recorded_at": "2025-05-15T02:24:00Z",
  "acceptance_result": "ACCEPTED_WITH_RESERVATION",
  "condition_code": "OUTER_CARTON_DENTED",
  "evidence_refs": ["BB-BG02", "ANH-K03-01"],
  "next_processing": "HOLD_FOR_INSPECTION"
}
```

`occurred_at` cho biết lúc nghiệp vụ xảy ra theo dữ liệu nguồn; `recorded_at` cho biết lúc hệ thống tiếp nhận bản ghi. Ví dụ trên tương ứng sự kiện lúc 02:20 UTC và ghi nhận lúc 02:24 UTC, tức trễ truyền bốn phút. Cần giữ thông tin múi giờ hoặc độ lệch UTC để không hiểu nhầm thứ tự giữa hai nước.

Một dấu thời gian trên thiết bị không tự đủ độ tin cậy. Khi đồng hồ lệch hoặc dữ liệu mâu thuẫn, hệ thống cần dùng thêm chặng, quan hệ sự kiện và hồ sơ xác nhận; không chỉ chọn bản ghi có thời gian lớn nhất.

### 8.2. Hai dạng quét trùng cần xử lý khác nhau

**Gửi lại cùng thông điệp:** thiết bị hoặc đối tác gửi cùng `event_id` nhiều lần vì chưa nhận phản hồi. Hệ thống xử lý có tính lặp an toàn: trả lại kết quả đã xử lý, không thêm một lần nhận kiện, không tăng tồn và không phát thông báo mới. Nếu cùng mã sự kiện nhưng nội dung khác, phải báo xung đột, không im lặng ghi đè.

**Quét lặp tạo mã sự kiện khác:** hai nhân viên quét cùng kiện cho cùng kết quả trong cùng lượt. Hệ thống vẫn có thể lưu hai quan sát, nhưng chỉ tạo một kết quả nhận có hiệu lực cho cặp `lượt bàn giao + kiện`. Nếu hai quan sát có kết quả khác nhau, chuyển xử lý xung đột, không mặc định bỏ bản ghi thứ hai.

Không chống trùng bằng mã kiện đơn độc. Kiện đó còn được quét ở các chặng khác, tại điểm nhận khác hoặc trong lần giao cuối; các hoạt động này là hợp lệ và phải lưu được.

### 8.3. Cập nhật sai thứ tự

Giả sử điểm đích đã xác nhận nhận K01, sau đó hệ thống mới nhận sự kiện K01 rời điểm trung chuyển thuộc chặng trước. Cần:

1. Lưu sự kiện đến muộn với cả thời gian xảy ra và thời gian ghi nhận.
2. Gắn vào đúng chặng và xác minh quan hệ với lịch sử.
3. Giữ trạng thái hiện hành `đã tiếp nhận tại đích` nếu sự kiện muộn nhất quán với hành trình.
4. Không tạo thêm một lần chuyển giao hoặc kéo trạng thái về `đang vận chuyển`.

Nếu nội dung đến muộn nói K01 đã bị trả lại trước khi tiếp nhận nhưng không có bước giải thích tiếp theo, đó là mâu thuẫn cần xác minh, không phải dữ liệu để tự động chấp nhận theo thứ tự đến.

### 8.4. Mất kết nối không xóa nghĩa vụ lưu bằng chứng

Khi thiết bị không có mạng, cần phân biệt:

- Đã kiểm đếm thực tế nhưng chưa đồng bộ.
- Đã có xác nhận hai bên theo phương thức ngoại tuyến được cho phép.
- Đã được hệ thống trung tâm kiểm tra và ghi nhận hiệu lực.

Quy trình có thể cho phép biên bản ngoại tuyến cùng danh sách kiện và người xác nhận. Khi đồng bộ, hệ thống giữ mã sự kiện ổn định, kiểm tra phiên bản bảng kê, quyền xác nhận và các kết quả có thể đã được gửi từ thiết bị khác. Không tự thêm thời điểm nghiệp vụ mới chỉ vì vừa có mạng.

Trong thời gian chưa đồng bộ, các màn hình khác phải thể hiện trạng thái chờ hoặc độ trễ dữ liệu phù hợp. Quyền đưa hàng sang bước tiếp theo khi chưa có xác nhận trung tâm là quyết định vận hành cần được phê duyệt riêng, không phải hệ quả mặc định của khả năng lưu ngoại tuyến.

## 9. Sản phẩm mẫu: bốn kiện, hai lần bàn giao

### 9.1. Dữ kiện giả định

Một dịch vụ từ nước A sang nước B vận chuyển đồ nhựa gia dụng thông thường. Kho gom A giao cho đơn vị vận tải C; C giao tiếp cho kho đích D. Bảng kê `BK-81`, phiên bản 1, gắn vận đơn tham chiếu `VD-QT-81`:

| Đơn hàng | Kiện | Khối lượng dự kiến | COD phân bổ cho kiện |
|---|---|---:|---:|
| DH-701 | K01 | 2,0 kg | 40 USD |
| DH-701 | K02 | 3,0 kg | 20 USD |
| DH-702 | K03 | 1,5 kg | 0 USD |
| DH-703 | K04 | 2,5 kg | 10 USD |
| **Tổng** | **4 kiện** | **9,0 kg** | **70 USD** |

COD ở đây chỉ là dữ liệu thử nghiệm của một dịch vụ giả định đã cho phép thu hộ, với cùng đồng tiền đối chiếu và quy tắc giao một phần đã thống nhất. Không suy ra khả năng cung cấp dịch vụ COD hoặc đồng tiền thu hợp lệ tại một nước cụ thể. Khối lượng là dữ liệu đối chiếu, không thay thế danh tính kiện.

Tại nguồn, `BG-01` được A và C xác nhận: C nhận đủ K01, K02, K03, K04. Tại đích, `BG-02` dùng đúng `BK-81/v1` và ghi nhận:

| Kiện | Quan sát tại D | Kết quả bàn giao | Bên quản lý gần nhất theo hồ sơ sau khi chốt |
|---|---|---|---|
| K01 | Có, bao bì bình thường | Nhận bình thường | D |
| K02 | Có, bao bì bình thường | Nhận bình thường | D |
| K03 | Có, bao bì móp | Nhận có bảo lưu, chờ kiểm tra | D |
| K04 | Không thấy khi kết thúc kiểm đếm | Mở ngoại lệ thiếu kiện | C, vì chưa có xác nhận D nhận kiện; vị trí thực tế chưa xác minh |

Kiểm tra số liệu:

- Tập dự kiến: 4 kiện.
- Nhận thường: 2; nhận bảo lưu: 1; chưa thấy: 1.
- `4 = 2 + 1 + 0 + 1 + 0` theo công thức ở mục 6.
- Số kiện D nhận quản lý: 3; tổng khối lượng dự kiến của ba kiện này: 6,5 kg.
- Số kiện còn thiếu: 1, có khối lượng dự kiến 2,5 kg.
- Hai kiện có thể được xét xử lý tiếp là K01 và K02; K03 vẫn chờ kiểm tra. Ba kiện tiếp nhận không đồng nghĩa ba kiện sẵn sàng giao.

Khối lượng nhận thực đo, nếu có, phải là một trường khác. Không điền 6,5 kg vào `khối lượng thực đo` chỉ vì tổng dự kiến bằng con số đó.

### 9.2. Nhật ký bổ sung và kết quả mong đợi

| Dữ liệu phát sinh | Cách diễn giải đúng |
|---|---|
| Cùng sự kiện nhận K01 được gửi lại hai lần | Một kết quả nhận có hiệu lực, ba lần gửi không thành ba kiện |
| Một nhân viên khác quét lại K02 trong BG-02 với mã sự kiện mới | Lưu quan sát nếu cần; vẫn chỉ tính một kiện K02 được nhận |
| Sự kiện K01 rời điểm trước đến sau xác nhận D nhận | Bổ sung lịch sử, không làm lùi trạng thái K01 |
| Ảnh bao bì K03 tải lên chậm | Liên kết ảnh vào hồ sơ bảo lưu; không đổi tự động thành nhận bình thường |
| Có thông báo tìm thấy một kiện mang nhãn chưa ánh xạ | Chưa được đóng hồ sơ K04 cho đến khi xác minh đúng danh tính và xác nhận kết quả |
| C giao bổ sung đúng K04 trong BG-03, D xác nhận hợp lệ | Ghi lượt mới liên kết ngoại lệ cũ, cập nhật K04; không sửa BG-02 thành đã nhận đủ ngay từ đầu |

### 9.3. Tổng hợp lên đơn hàng

Sau BG-02:

- DH-701 có cả K01 và K02 đã đến điểm đích, nhưng chưa có bằng chứng giao cho người nhận cuối.
- DH-702 có K03 đã tiếp nhận nhưng đang chờ kiểm tra tình trạng.
- DH-703 chưa có xác nhận nhận K04 tại đích.

Trạng thái vận đơn nên cho biết tiếp nhận một phần và số liệu ngoại lệ. Trạng thái đơn phải tính từ các kiện liên quan, không lấy nhãn chung của vận đơn áp cho tất cả đơn.

### 9.4. Bộ quy tắc bàn giao dùng để nghiệm thu

Bảng dưới là đầu ra phân tích đã điền cho luồng A → C → D. Mỗi dòng chỉ được áp dụng khi xác định đúng kiện và đúng hoạt động nghiệp vụ; điều kiện chưa đủ phải được ghi rõ, không suy diễn là thành công.

| Quy tắc | Đầu vào và điều kiện | Kết quả vận hành phải lưu | Bằng chứng hoặc hồ sơ để kiểm lại |
|---|---|---|---|
| Q1: Chốt nguồn | BG-01, BK-81/v1, A và đại diện C có quyền cùng xác nhận bốn kiện | K01–K04 chuyển bên quản lý theo hồ sơ sang C; nhận 4/4 | Biên bản BG-01, danh sách bốn kiện, danh tính người xác nhận |
| Q2: Nhận thường ở đích | BG-02, D xác nhận K01 và K02 bình thường | D nhận quản lý hai kiện; chỉ xét xử lý tiếp sau kiểm tra các điều kiện dịch vụ | Biên bản BG-02, kết quả riêng K01 và K02 |
| Q3: Nhận bảo lưu | BG-02, D xác nhận K03 và tình trạng bao bì móp | D nhận quản lý K03 nhưng giữ chờ kiểm tra; không tự tạo giao cuối | Biên bản BG-02, ảnh ANH-K03-01, hồ sơ tình trạng K03 |
| Q4: Chưa thấy tại đích | K04 có trong BK-81/v1, kết thúc kiểm đếm BG-02 chưa thấy | Mở hồ sơ thiếu K04; bên quản lý gần nhất là C, vị trí chưa xác minh | Danh sách chênh lệch BG-02 và xác nhận nguồn BG-01 |
| Q5: Gửi/quét lại | K01 đã nhận, cùng sự kiện gửi lại hoặc quan sát cùng kết quả trong BG-02 | Giữ một kết quả nhận hiệu lực; không tăng tồn hoặc phát lại thông báo thành công | Nhật ký các lần gửi, khóa sự kiện và kết quả theo lượt + kiện |
| Q6: Dữ liệu ngoại tuyến hoặc đến muộn | Kiểm tra đúng chặng, phiên bản, quyền và sự nhất quán trước khi ghi hiệu lực | Giữ giờ nghiệp vụ gốc và giờ ghi nhận; không lùi tiến trình vì sự kiện chặng trước nhất quán | Bản ghi gốc, xác nhận ngoại tuyến hợp lệ và kết quả kiểm tra khi đồng bộ |
| Q7: Nhận bổ sung K04 | C giao đúng K04 trong BG-03, D xác nhận hợp lệ | D nhận quản lý K04 ở lượt mới; liên kết và đóng hồ sơ thiếu nếu đủ căn cứ, không sửa BG-02 thành nhận đủ | Biên bản BG-03, liên kết hồ sơ thiếu từ BG-02 |

Ảnh chụp kết quả ngay sau BG-02 là `dự kiến=4; nhận thường=2; bảo lưu=1; chưa thấy=1; D nhận quản lý=3; đủ điều kiện xét xử lý tiếp=2`. BG-01 đã chốt đủ, BG-02 đã chốt có ngoại lệ; không có chứng cứ giao cuối tại thời điểm này. Đây là kết quả đối chiếu đầu-cuối từ nguồn đến đích, không phải kết luận đơn hàng đã hoàn thành.

Ba lựa chọn thiết kế cần bảo vệ khi trao đổi với vận hành:

1. **Chốt theo danh tính kiện và phiên bản bảng kê:** thiếu K04 không thể được bù bằng một kiện bất kỳ; nhờ vậy hai bên giải thích được cả danh sách dự kiến và thực nhận.
2. **Tách nhận quản lý khỏi sẵn sàng xử lý:** K03 thuộc D sau xác nhận bảo lưu nhưng vẫn bị giữ kiểm tra; thiết kế tránh đẩy hàng có bất thường sang giao cuối chỉ vì đã nhập kho.
3. **Lưu điều chỉnh và lượt bổ sung thay vì ghi đè:** BG-03 phản ánh thời điểm nhận K04 thật, còn BG-02 giữ sự thật từng thiếu; nhật ký muộn hoặc ngoại tuyến bổ sung chứng cứ mà không tạo thêm lần nhận có hiệu lực.

Nếu tìm thấy kiện nhãn lạ trước khi có BG-03, chưa áp dụng Q7 cho K04. Phải xác minh ánh xạ, thẩm quyền và xác nhận nhận đúng kiện; ngoại lệ chưa đủ chứng cứ tiếp tục mở với người xử lý được chỉ định.

## 10. Bằng chứng giao hàng và COD sau khi tiếp nhận

### 10.1. Bằng chứng bàn giao không thay cho bằng chứng giao cuối

Biên bản BG-02 chỉ chứng minh kết quả giữa C và D theo các kiện đã xác nhận. Nếu K01 và K02 được đưa đi giao cuối, mỗi lần giao phải có mã lần giao, kiện liên quan, người thực hiện, thời điểm, kết quả và bằng chứng giao hàng theo chính sách dịch vụ.

Một lần giao không thành công không được tạo nghĩa vụ COD như giao thành công nếu quy tắc dịch vụ không quy định như vậy. Một chữ ký tại cửa kho D cũng không được tái sử dụng thành chữ ký của người nhận cuối.

### 10.2. Đối soát theo phần thực sự phát sinh nghĩa vụ thu

Tiếp tục ví dụ: K01 và K02 được giao thành công trong hai lần giao hợp lệ; điều kiện thu hộ cho cả hai đã phát sinh. K03 chưa giao, K04 còn trong hồ sơ thiếu nên chưa phát sinh nghĩa vụ thu hộ ở bước giao cuối.

| Kiện | COD đến hạn theo kết quả giao | Tiền thực thu có chứng từ | Chênh lệch thực thu trừ đến hạn |
|---|---:|---:|---:|
| K01 | 40 USD | 40 USD | 0 USD |
| K02 | 20 USD | 15 USD | -5 USD |
| **Tổng phần đã giao** | **60 USD** | **55 USD** | **-5 USD** |

Kết luận đúng là thiếu 5 USD trên phần đã đến hạn thu, không phải thiếu 15 USD so với tổng COD 70 USD của lô. Khoản 10 USD của K04 chưa đến hạn thu trong tình huống này. Cần mở hồ sơ lệch tiền cho K02 và kiểm tra bằng chứng giao, khoản thu và bảng kê COD.

Không được làm cho số tiền khớp bằng cách sửa hồi tố COD từ 20 xuống 15 USD hoặc đổi kết quả giao thành thất bại khi hàng đã được giao thật. Nếu có điều chỉnh được phép, phải có căn cứ và bản ghi điều chỉnh riêng. Thu hộ từ khách và nộp tiền cho đơn vị quản lý cũng là hai bước khác nhau; 55 USD đã thu chưa tự chứng minh 55 USD đã được nộp và quyết toán.

Nếu một đơn có nhiều kiện nhưng COD chỉ được thu một lần cho cả đơn, BA phải xác định kiện hoặc mốc nào kích hoạt thu, điều kiện giao một phần và cơ chế chống thu hai lần. Không tự chia đều COD theo số kiện. Trường hợp bảng kê dùng nhiều đồng tiền phải đối chiếu riêng từng đồng tiền; chuyển đổi và làm tròn chỉ thực hiện theo quy tắc đã được phê duyệt.

## 11. Ngoại lệ cần thiết kế thành luồng có điểm kết thúc

| Ngoại lệ | Xử lý ban đầu | Điều kiện để kết thúc đúng |
|---|---|---|
| Thiếu kiện | Giữ kết quả nhận thực tế, đối chiếu bảng kê và lần xác nhận trước | Có kết quả tìm thấy và nhận bổ sung, hoặc kết luận xử lý khác được duyệt với hồ sơ liên quan |
| Thừa kiện ngoài bảng kê | Ghi khu vực lưu và mã quan sát; không nhận vào đơn ngẫu nhiên | Xác minh danh tính, nguồn chuyển, quyền tiếp nhận và xác nhận bổ sung hoặc phương án hoàn trả được duyệt |
| Nhận có bảo lưu do bao bì hỏng | Ghi tình trạng, bằng chứng và hạn chế xử lý tiếp | Có kết quả kiểm tra và quyết định giải phóng, đóng lại hoặc xử lý tiếp theo đúng thẩm quyền |
| Nhãn không đọc được | Tạo quan sát ngoại lệ và giữ dấu vết nhận diện đang có | Xác minh được kiện, ánh xạ nhãn hoặc nhãn thay thế có căn cứ |
| Hai bên xác nhận số lượng khác nhau | Lưu cả hai phiên bản ý kiến, chặn tự chốt đủ | Hai bên thống nhất kết quả hoặc có quyết định phân xử theo quy trình |
| Chọn sai phiên bản bảng kê | Giữ sự kiện gốc, đánh dấu chờ đối chiếu | Xác định phiên bản có hiệu lực và điều chỉnh có dấu vết |
| Chênh lệch COD | Tách ngoại lệ tài chính khỏi tiến trình vận chuyển | Khoản chênh lệch được xử lý, nộp bổ sung hoặc điều chỉnh có phê duyệt và chứng từ |

Mỗi hồ sơ cần có người chịu trách nhiệm theo dõi, thời điểm mở, thời hạn theo thỏa thuận, bằng chứng thiếu và bước tiếp theo. Hết hạn không có nghĩa tự động kết luận lỗi thuộc về một bên. Cơ chế nhắc việc hoặc chuyển cấp phải dựa vào thời hạn đã được xác nhận cho tuyến, không lấy một con số chung áp cho mọi chặng xuyên biên giới.

## 12. Tiêu chí nghiệm thu ở mức nghiệp vụ

Những tiêu chí dưới đây minh họa cách chuyển yêu cầu thành kết quả quan sát được, gắn trực tiếp với luồng kho và giao nhận.

### AC-01: Bàn giao đủ tại nguồn

**Cho trước** BK-81/v1 có bốn kiện và đại diện C được quyền nhận tại A. **Khi** A và C hoàn tất xác nhận BG-01 cho đúng bốn kiện. **Thì** mỗi kiện có một kết quả chuyển giao có hiệu lực, bên quản lý theo hồ sơ là C, tổng đã nhận là bốn; hệ thống lưu được căn cứ và người xác nhận. Chỉ quét xuất một phía chưa thỏa tiêu chí này.

### AC-02: Tiếp nhận một phần và nhận bảo lưu

**Cho trước** BG-02 có kết quả như mục 9. **Khi** D và C chốt biên bản. **Thì** hệ thống hiển thị ba kiện đã tiếp nhận, một kiện chưa thấy; K03 chờ kiểm tra và K04 có hồ sơ thiếu. Không kiện nào ngoài K01, K02 được tự đưa vào nhóm sẵn sàng xử lý tiếp chỉ vì lô đã được chốt.

### AC-03: Gửi lại sự kiện không gây tác dụng kép

**Cho trước** sự kiện nhận K01 đã có hiệu lực. **Khi** nguồn gửi lại cùng mã và cùng nội dung. **Thì** số kiện nhận và tồn không thay đổi, không phát thêm thông báo thành công. Nếu cùng mã nhưng khác nội dung, hệ thống ghi nhận xung đột để xử lý thay vì ghi đè kết quả cũ.

### AC-04: Quét lặp không làm mất lịch sử hợp lệ

**Cho trước** K02 đã nhận trong BG-02. **Khi** một quan sát nhận cùng kết quả với mã sự kiện khác được gửi đến. **Thì** số kiện vẫn không tăng. **Khi** K02 được quét trong một lần giao cuối hợp lệ, **thì** sự kiện đó vẫn được lưu, vì khác hoạt động nghiệp vụ và không phải bản trùng của BG-02.

### AC-05: Sự kiện đến muộn không làm lùi tiến trình

**Cho trước** K01 đã tiếp nhận hợp lệ tại D. **Khi** sự kiện nhất quán thuộc chặng trước đến sau. **Thì** lịch sử được bổ sung với cả hai dấu thời gian, trạng thái hiện hành vẫn là đã tiếp nhận tại D. Dữ liệu mâu thuẫn phải chuyển xác minh, không tự ghi đè.

### AC-06: Ngoại tuyến đồng bộ có đối chiếu

**Cho trước** nhân viên đã có biên bản ngoại tuyến hợp lệ cho K03, nhưng trung tâm chưa nhận dữ liệu. **Khi** thiết bị kết nối lại và gửi bản ghi hai lần. **Thì** hệ thống giữ thời điểm nghiệp vụ gốc, chỉ ghi một kết quả nhận có hiệu lực sau khi kiểm tra, giữ tình trạng bảo lưu và liên kết được bằng chứng tải lên sau. Không lấy giờ đồng bộ thay cho giờ nhận thực tế.

### AC-07: Kiện ngoài bảng kê không bù cho kiện thiếu

**Cho trước** K04 chưa thấy và một kiện khác ngoài BK-81 xuất hiện. **Khi** nhân viên quét kiện ngoài danh sách. **Thì** hệ thống không đổi kết quả thành đủ bốn kiện, vẫn giữ ngoại lệ K04 và mở luồng xác minh kiện ngoài bảng kê. Việc bổ sung được duyệt, nếu có, phải có dấu vết riêng.

### AC-08: Điều chỉnh không xóa biên bản gốc

**Cho trước** BG-02 đã chốt thiếu K04. **Khi** K04 được tiếp nhận trong BG-03. **Thì** lịch sử BG-02 vẫn thể hiện thiếu tại thời điểm đó; BG-03 bổ sung kết quả nhận, đóng hoặc chuyển hồ sơ liên quan theo điều kiện đã định. Báo cáo hiện tại và báo cáo tại thời điểm BG-02 phải đều giải thích được.

### AC-09: COD lệch nhưng không làm sai sự thật giao hàng

**Cho trước** K01 và K02 có bằng chứng giao thành công và nghĩa vụ COD tổng 60 USD. **Khi** bảng kê thu có 55 USD. **Thì** hệ thống ghi thiếu 5 USD, xác định được dòng K02 và chứng từ liên quan; không đổi kết quả giao, không tự sửa nghĩa vụ và không tính thêm COD của K04 chưa giao.

### AC-10: Phân quyền và dữ liệu không đủ

**Cho trước** tài khoản không được quyền nhận tại điểm D, hoặc không xác định được phiên bản bảng kê. **Khi** tài khoản yêu cầu chốt bàn giao. **Thì** hệ thống không hoàn tất chuyển giao tự động, ghi rõ nguyên nhân và chuyển đúng bước xác minh. Dữ liệu chưa đủ không được thay bằng một xác nhận mặc định.

## 13. Màn hình và chỉ số giúp vận hành ra quyết định

Màn hình đối soát bàn giao nên đặt cạnh nhau danh sách dự kiến, kết quả thực nhận và hồ sơ chênh lệch. Người dùng cần lọc theo mã kiện, lượt bàn giao, chặng và phiên bản bảng kê; từ mỗi dòng có thể mở nhật ký và bằng chứng phù hợp với quyền truy cập.

Một số chỉ số có ích:

- **Tỷ lệ nhận lần đầu theo kiện:** số kiện dự kiến được chấp nhận trong lượt nhận đầu chia số kiện dự kiến của chính lượt đó. Phải nói rõ nhận có bảo lưu được tính hay tách riêng.
- **Tỷ lệ kiện chờ xử lý sau tiếp nhận:** số kiện đã nhận nhưng chưa đủ điều kiện sang bước tiếp theo chia số kiện đã nhận, tại một thời điểm chụp dữ liệu.
- **Độ trễ đồng bộ:** khoảng cách giữa thời điểm nghiệp vụ đã chuẩn hóa và thời điểm hệ thống nhận; số liệu âm hoặc bất thường cần kiểm tra đồng hồ và nguồn.
- **Thời gian mở hồ sơ thiếu:** từ lúc chốt chưa thấy đến thời điểm có kết quả xử lý, hoặc thời điểm báo cáo nếu chưa đóng.
- **Tỷ lệ chênh lệch COD:** phải xác định mẫu số là nghĩa vụ đã đến hạn thu, không lấy toàn bộ COD dự kiến của lô chưa giao hết.

Không trộn đơn vị đơn hàng, kiện và lượt quét trong cùng tỷ lệ. Với BG-02, `3/4 kiện đã tiếp nhận` khác `2/3 đơn có ít nhất một kiện đến`; hai thông tin phục vụ câu hỏi khác nhau. Các lần gửi trùng không được làm đẹp tỷ lệ tiếp nhận hoặc tạo thêm khối lượng công việc giả.

BA cũng cần hỏi ai sử dụng chỉ số và quyết định nào được đưa ra từ đó. Độ trễ đồng bộ cao có thể cần xử lý kết nối hoặc lịch gửi dữ liệu, trong khi thiếu kiện cần điều tra vận hành; không thể giải quyết cả hai bằng cách yêu cầu nhân viên quét nhiều lần hơn.

## Lỗi thường gặp và cách sửa

| Biểu hiện hoặc cách làm sai | Nguyên nhân và hệ quả thực tế | Cách sửa cụ thể |
|---|---|---|
| Gửi bảng kê xong thì cập nhật cả lô thành đã được vận tải nhận | Đồng nhất chuyển thông tin với chuyển hàng; kiện chưa được nhận bị mất khỏi danh sách chờ tại nguồn | Sai: gửi BK-81 là nhận 4/4 → Đúng: chỉ ghi đã gửi dữ liệu; chờ xác nhận hợp lệ từng kiện trong BG-01 |
| Đếm năm lần quét thành năm kiện | Dùng số bản ghi làm số lượng vật lý; tồn và tỷ lệ tiếp nhận tăng giả | Chống gửi lại theo mã sự kiện; tổng hợp kết quả theo lượt + kiện; lưu quan sát lặp nhưng chỉ tính một kết quả có hiệu lực |
| Lấy kiện X09 ngoài bảng kê bù cho K04 chưa thấy | Chỉ so tổng lượng, bỏ qua danh tính; hồ sơ thiếu bị đóng dù chưa tìm đúng hàng | Giữ tập ngoài bảng kê riêng; mở hồ sơ X09 và tiếp tục hồ sơ K04 cho đến khi có bằng chứng xác minh |
| Cho K03 bảo lưu vào luồng giao cuối ngay | Dùng một cờ nhập kho thay cho trạng thái tình trạng; hàng chưa kiểm tra được phân công giao | Tách bên quản lý D khỏi cờ chờ kiểm tra; chỉ giải phóng sau quyết định đúng quyền và lưu căn cứ |
| Bản ghi chặng trước đến sau làm kiện quay lại đang vận chuyển | Lấy bản ghi đến cuối làm sự thật mới nhất; vận hành truy tìm sai điểm | Lưu cả hai thời điểm, gắn đúng chặng và kiểm tra quan hệ; sự kiện nhất quán chỉ bổ sung lịch sử, mâu thuẫn chuyển xác minh |
| Khi có mạng, tạo mã mới và lấy giờ đồng bộ làm giờ bàn giao | Không giữ định danh và giờ nghiệp vụ ngoại tuyến; vừa nhận trùng vừa làm sai thời gian xử lý | Giữ mã sự kiện ổn định, giờ xảy ra gốc, phiên bản bảng kê và bằng chứng; kiểm tra trước khi ghi hiệu lực, hiển thị trạng thái chưa đồng bộ |
| Tính thiếu COD 15 USD từ 70 USD dự kiến trừ 55 USD thực thu | Bỏ qua phần chưa phát sinh nghĩa vụ thu; truy thu sai và có thể sửa sai sự thật giao hàng | Chỉ đối chiếu 60 USD đã đến hạn thu với 55 USD; mở lệch 5 USD ở K02, giữ riêng 10 USD của K04 chưa đến hạn và kiểm tra cả nộp tiền |

## Bài thực hành

Bốn bài dưới đây là các tình huống độc lập, từ đối chiếu cơ bản đến thiết kế tổng hợp. Mọi mã và số liệu là dữ liệu học tập; không cộng dồn kết quả giữa các bài.

### Bài 1. Bàn giao một phần và nhận bổ sung

Bảng kê BK-81/v1 có bốn kiện K01 đến K04. COD được phân bổ hợp lệ: K01 = 40 USD, K02 = 20 USD, K03 = 0 USD, K04 = 10 USD, tổng 70 USD; chỉ giao cuối thành công mới phát sinh nghĩa vụ thu theo phân bổ này. C đã được A bàn giao đủ bốn kiện trong BG-01. Xét riêng thời điểm tiếp nhận BG-02 tại D:

- D đã nhận bình thường K01, K02 và nhận bảo lưu K03.
- K04 chưa thấy khi chốt kiểm đếm.
- Thông điệp nhận K01 bị gửi lại hai lần sau bản gửi đầu.
- Sau khi chốt, có một kiện mã X09 không nằm trong bảng kê được đưa đến, chưa có ánh xạ được xác minh.
- Thiết bị gửi muộn một sự kiện K02 thuộc chặng trước, nhất quán với hành trình.

Hãy trả lời:

1. D đã nhận quản lý bao nhiêu kiện trong bảng kê? Có bao nhiêu kiện được xét xử lý tiếp ngay theo giả định bài học?
2. X09 có làm BG-02 trở thành nhận đủ bốn kiện không? Cần những hồ sơ nào?
3. Cần hiển thị gì cho K04 để không khẳng định sai vị trí hoặc trách nhiệm pháp lý?
4. Số lần gửi thông điệp của K01 và sự kiện muộn của K02 có làm thay đổi số kiện đã nhận không?
5. Nếu sau đó K01 và K02 giao thành công, thu lần lượt 40 và 15 USD, số tiền thiếu là bao nhiêu và căn cứ nào cần đối chiếu?
6. Viết một tiêu chí nghiệm thu cho trường hợp D nhận bổ sung K04 trong một lượt mới.

Đầu ra: một bảng kết quả theo kiện, kết luận kiểm đếm và COD, cùng một tiêu chí Cho trước–Khi–Thì cho nhận bổ sung.

### Bài 2. Quét trùng và cập nhật sai thứ tự

BG-20 dùng bảng kê hợp lệ có duy nhất kiện P11. Nguồn C đã nhận P11 ở chặng trước; đại diện kho đích D có quyền và xác nhận nhận bình thường. Trung tâm nhận dữ liệu theo thứ tự sau:

| Thứ tự nhận | Mã sự kiện | Nội dung |
|---:|---|---|
| 1 | EV-20 | D nhận P11 trong BG-20 lúc 10:00 +07:00, ghi nhận 03:02 UTC, bằng chứng hợp lệ |
| 2 | EV-20 | Gửi lại nguyên nội dung dòng 1 |
| 3 | EV-21 | Nhân viên khác quét nhận bình thường P11 trong chính BG-20, phù hợp bằng chứng dòng 1 |
| 4 | EV-19 | P11 rời điểm trước lúc 09:00 +07:00, nhận dữ liệu 03:05 UTC, nhất quán với chặng đã biết |
| 5 | EV-20 | Cùng mã nhưng nội dung bị đổi thành D không nhận P11, không có điều chỉnh được duyệt |

Đầu ra: lập bảng năm dòng nêu cách xử lý mỗi bản ghi, số kiện nhận có hiệu lực sau từng dòng, trạng thái hiện hành và ngoại lệ cần mở. Tính độ trễ đồng bộ của dòng 1; giải thích vì sao không dùng mã kiện đơn độc làm khóa chống trùng.

### Bài 3. Đồng bộ ngoại tuyến và sai phiên bản

Lượt BG-30 có bảng kê được hai bên chốt là BK-30/v2, gồm Q21 và Q22. Chính sách cho phép biên bản ngoại tuyến và nhận bảo lưu, nhưng không cho xử lý tiếp khi chưa có quyết định kiểm tra. Trung tâm chưa có kết quả nhận nào. Khi kết nối lại:

- Thiết bị T1 gửi EV-Q21 hai lần, nội dung giống nhau: nhận bảo lưu Q21 trong BG-30 lúc 14:10 +08:00, BK-30/v2, tài khoản có quyền, biên bản ký hợp lệ; ảnh được tải lên sau. Trung tâm ghi nhận bản gửi đầu lúc 06:25 UTC.
- T2 gửi một quan sát khác mã sự kiện nhưng cùng kết quả, cùng lượt và cùng kiện Q21, phù hợp biên bản của T1.
- Một bản ghi nhận Q22 tham chiếu BK-30/v1. Chưa có phê duyệt chuyển kết quả từ phiên bản cũ sang v2, chưa có căn cứ đủ để xác nhận nhận Q22 trong lượt hiện tại.

Đầu ra: lập kết quả trung tâm cho từng kiện, xác định số kiện đã nhận quản lý và đủ điều kiện xử lý tiếp, thời gian nghiệp vụ và độ trễ của Q21. Nêu thông tin cần giữ để xử lý Q22 và viết hai tiêu chí nghiệm thu: ảnh đến sau, bản ghi sai phiên bản.

### Bài 4. Thiết kế đối soát bàn giao gắn giao cuối và COD

Nguồn S bàn giao đủ R31, R32, R33 cho vận tải V trong BG-40. BK-40/v1 gắn vận đơn VD-40 gồm ba kiện thuộc ba đơn độc lập. Tại kho đích W, BG-41 chốt R31 nhận thường, R32 nhận bảo lưu chờ kiểm tra, R33 chưa thấy. Chính sách cho phép nhận một phần và chưa giải phóng R32. Sau đó:

- R31 có lần giao cuối LG-31 thành công, bằng chứng hợp lệ; COD đến hạn 50 USD, thực thu 45 USD có chứng từ.
- R32 có COD dự kiến 0 USD, chưa được giao cuối.
- R33 có COD dự kiến 30 USD, chỉ đến hạn khi giao cuối thành công. V giao bổ sung R33 bình thường cho W trong BG-42, đủ quyền và bằng chứng; chưa có lần giao cuối nào cho R33.
- Không có kiện khác hoặc khoản điều chỉnh nghĩa vụ thu trong tình huống này. Các số tiền cùng đồng tiền; tiền đã nộp chưa được cung cấp.

Đầu ra: thiết kế một bảng ảnh chụp ngay sau BG-41 và một bảng sau BG-42, thể hiện bên quản lý theo hồ sơ, tình trạng xử lý, hồ sơ ngoại lệ và căn cứ. Tính nghĩa vụ đến hạn, thực thu, chênh lệch ở ảnh chụp cuối; viết ba tiêu chí Cho trước–Khi–Thì về nhận bổ sung, chặn giao R32 và xử lý lệch COD mà không sửa lịch sử giao.

### Đáp án gợi ý bài thực hành

<details>
<summary>Xem đáp án Bài 1–4</summary>

**Bài 1. Bàn giao một phần và nhận bổ sung**

1. D nhận quản lý ba kiện: K01, K02 và K03. Chỉ K01, K02 có thể được xét xử lý tiếp ngay; K03 đang chờ kiểm tra và mọi điều kiện khác của dịch vụ vẫn phải được đáp ứng.
2. Không. X09 là kiện ngoài bảng kê, không thay thế được danh tính K04. Cần hồ sơ xác minh X09 và tiếp tục giữ hồ sơ thiếu K04; nếu có quyết định tiếp nhận bổ sung phải có căn cứ và xác nhận phù hợp.
3. K04 chưa có xác nhận nhận tại D; bên quản lý gần nhất theo hồ sơ là C; vị trí thực tế chưa xác minh. Chưa kết luận ai phải bồi thường chỉ từ kết quả này.
4. Không. K01 vẫn là một kiện được nhận; sự kiện muộn của K02 chỉ bổ sung lịch sử nhất quán, không tạo thêm kiện và không làm lùi trạng thái.
5. Nghĩa vụ đã đến hạn thu là 60 USD, thực thu 55 USD, thiếu 5 USD ở K02. Đối chiếu bằng chứng giao cuối, phân bổ COD đã được xác nhận, giao dịch thu và bảng kê thu hộ; không dùng biên bản nhận kho làm bằng chứng người nhận cuối đã thanh toán.
6. Ví dụ: cho trước BG-02 đã chốt thiếu K04, khi D xác nhận đúng K04 trong BG-03 có quyền và bằng chứng hợp lệ, thì hệ thống ghi một lần nhận bổ sung, cập nhật bên quản lý hiện hành, liên kết hồ sơ thiếu và giữ nguyên kết quả lịch sử BG-02.

| Kiện | Kết quả BG-02 | Được xét xử lý tiếp ngay? | Hồ sơ cần theo dõi |
|---|---|---|---|
| K01 | D nhận thường | Có, nếu các điều kiện khác đủ | Kết quả nhận và các lần gửi lặp |
| K02 | D nhận thường | Có, nếu các điều kiện khác đủ | Sự kiện chặng trước đến muộn; sau giao có lệch COD |
| K03 | D nhận bảo lưu | Không | Tình trạng bao bì và quyết định kiểm tra |
| K04 | Chưa thấy, bên quản lý gần nhất là C | Không | Hồ sơ thiếu, vị trí chưa xác minh |

**Bài 2. Quét trùng và cập nhật sai thứ tự**

| Dòng | Cách xử lý | Số kiện nhận hiệu lực | Trạng thái và ngoại lệ |
|---:|---|---:|---|
| 1 | Kiểm tra hợp lệ và ghi kết quả nhận P11 | 1 | D nhận quản lý P11, bình thường |
| 2 | Trả kết quả đã xử lý, không tăng tồn hoặc thông báo thành công lần nữa | 1 | Giữ nguyên; đây là gửi lại |
| 3 | Giữ quan sát lặp nhưng không tạo thêm kết quả nhận theo BG-20 + P11 | 1 | Giữ nguyên; khác mã sự kiện không thành kiện mới |
| 4 | Bổ sung lịch sử chặng trước với hai thời điểm | 1 | Vẫn đã nhận tại D, vì sự kiện nhất quán không đảo tiến trình |
| 5 | Ghi xung đột cùng mã khác nội dung, không ghi đè | 1 | Giữ kết quả đã xác nhận và gắn ngoại lệ chờ xác minh, không tự coi dòng 5 là điều chỉnh |

10:00 +07:00 là 03:00 UTC, nên độ trễ dòng 1 bằng 2 phút. Chống trùng chỉ bằng P11 sẽ loại nhầm quét chặng trước và các lần giao cuối hợp lệ; cần tách định danh thông điệp khỏi kết quả theo hoạt động + kiện.

**Bài 3. Đồng bộ ngoại tuyến và sai phiên bản**

Q21 có một kết quả nhận bảo lưu tại trung tâm sau kiểm tra: bên quản lý theo hồ sơ là kho nhận, vẫn chờ kiểm tra; hai lần gửi EV-Q21 và quan sát của T2 không tăng thành ba kiện. Q22 giữ `chờ xác minh phiên bản/chưa có xác nhận nhận hiệu lực trong BG-30`, không tự động cộng nhận. Tổng nhận quản lý hiện có là 1, số đủ điều kiện xử lý tiếp là 0 vì Q21 bị giữ kiểm tra và Q22 chưa đủ căn cứ.

Giờ nghiệp vụ Q21 là 14:10 +08:00, tương đương 06:10 UTC; ghi nhận 06:25 UTC nên trễ 15 phút. Giữ mã sự kiện gốc, thiết bị, phiên bản bảng kê, hai thời điểm, người xác nhận và chứng cứ; với Q22 phải đối chiếu danh sách/phiên bản thực dùng, thẩm quyền và biên bản gốc, rồi ghi quyết định có dấu vết. Không tự chuyển v1 thành v2 chỉ vì biết Q22 nằm trong bảng kê mới.

- **AC ảnh đến sau:** Cho trước Q21 đã nhận bảo lưu hợp lệ và ảnh chưa tải xong, khi ảnh đúng tham chiếu được đồng bộ, thì liên kết ảnh vào hồ sơ Q21, không tạo lần nhận mới và không bỏ cờ kiểm tra. Ảnh là bằng chứng bổ sung, không phải quyết định giải phóng hàng.
- **AC phiên bản sai:** Cho trước BG-30 dùng v2 nhưng bản ghi Q22 dẫn v1 chưa được đối chiếu, khi trung tâm nhận bản ghi, thì giữ nguyên bản gốc ở trạng thái chờ xác minh, hiển thị lý do và người xử lý; không cộng kết quả nhận hiệu lực cho đến khi đủ căn cứ. Cách này không khẳng định sai việc đã hoặc chưa có hàng vật lý.

**Bài 4. Thiết kế tổng hợp**

Ảnh chụp ngay sau BG-41, trước LG-31:

| Kiện | Bên quản lý gần nhất theo hồ sơ | Tình trạng xử lý | Ngoại lệ và căn cứ |
|---|---|---|---|
| R31 | W | Nhận thường, được xét xử lý tiếp | BG-41 và kết quả theo kiện; chưa có giao cuối tại ảnh chụp này |
| R32 | W | Chờ kiểm tra, không phân công giao | BG-41, hồ sơ bảo lưu mở |
| R33 | V | Chưa có xác nhận W nhận, vị trí chưa xác minh | BG-40, chênh lệch BG-41, hồ sơ thiếu mở |

Ảnh chụp sau BG-42 và LG-31:

| Kiện | Bên quản lý gần nhất trong chuỗi kho–vận tải theo hồ sơ | Tình trạng xử lý hiện tại | Ngoại lệ và căn cứ |
|---|---|---|---|
| R31 | W là bên nhận gần nhất trong chuỗi kho–vận tải; đã có giao cuối riêng | Đã giao cuối thành công, không còn tồn khả dụng của W | LG-31 và bằng chứng giao; hồ sơ COD thiếu 5 USD mở |
| R32 | W | Vẫn chờ kiểm tra | BG-41, bảo lưu chưa được giải phóng |
| R33 | W | Nhận thường, được xét xử lý tiếp, chưa giao cuối | BG-42 liên kết hồ sơ thiếu BG-41; đóng hồ sơ thiếu khi đủ căn cứ, giữ lịch sử thiếu cũ |

BG-41 nhận quản lý 2/3 kiện nhưng chỉ R31 được xét xử lý tiếp. Sau BG-42, W đã tiếp nhận đủ ba kiện qua hai lượt, không có nghĩa BG-41 từng nhận đủ. COD đến hạn = 50 USD của R31, thực thu = 45 USD, chênh lệch = -5 USD; 30 USD của R33 chưa đến hạn. Chưa đủ dữ liệu kết luận đã nộp hoặc đã quyết toán 45 USD.

- **AC nhận bổ sung:** Cho trước BG-41 thiếu R33, khi V và W xác nhận đúng R33 trong BG-42 hợp lệ, thì cập nhật kết quả hiện hành và liên kết hồ sơ thiếu, giữ nguyên BG-41 là nhận thiếu tại thời điểm chốt. Điều này bảo toàn cả hiện tại và lịch sử.
- **AC chặn giao:** Cho trước R32 chưa có quyết định giải phóng, khi điều phối yêu cầu đưa R32 vào giao cuối, thì hệ thống không cho hoàn tất phân công và hiển thị hồ sơ cần xử lý. Đã nhận quản lý chưa đáp ứng điều kiện giao.
- **AC lệch COD:** Cho trước LG-31 có bằng chứng giao thành công và nghĩa vụ 50 USD, khi đối chiếu 45 USD thực thu, thì mở lệch 5 USD có chứng từ, không sửa LG-31 hoặc hạ nghĩa vụ xuống 45 USD. Sự thật giao hàng và việc xử lý thiếu tiền được lưu riêng.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao biên bản ký ở cửa kho đích không đủ để cập nhật đơn thành giao thành công cho người nhận cuối?
2. Quy tắc chống gửi lại thông điệp và quy tắc đếm duy nhất kiện trong một lượt giải quyết hai vấn đề khác nhau như thế nào?
3. Vì sao phải giữ cả phiên bản bảng kê cũ khi đã có bản điều chỉnh được duyệt?
4. Khi báo cáo ghi bên quản lý gần nhất theo hồ sơ là vận tải, có được suy ra chính xác vị trí hiện tại hoặc trách nhiệm bồi thường không? Vì sao?
5. Một khoản đã thu từ khách có tự chứng minh khoản đó đã nộp và được quyết toán không? Cần tách những mốc nào?
6. Tại sao tỷ lệ kiện tiếp nhận nên tách nhận bảo lưu khỏi chỉ số kiện sẵn sàng xử lý tiếp?

### Đáp án gợi ý câu hỏi tự kiểm tra

<details>
<summary>Xem đáp án Câu 1–6</summary>

1. Biên bản xác nhận quan hệ giữa vận tải và kho cho đúng lượt, không chứng minh người nhận cuối đã nhận hàng. Giao cuối phải có lần giao và bằng chứng riêng, nếu không đơn có thể bị kết thúc quá sớm.
2. Chống gửi lại dùng định danh thông điệp để không xử lý cùng yêu cầu nhiều lần. Đếm kiện theo lượt ngăn hai quan sát khác mã cùng tạo hai kết quả nhận; vẫn cần giữ các hoạt động hợp lệ khác của cùng kiện.
3. Biên bản và sự kiện cũ phải được diễn giải theo tập dự kiến có hiệu lực lúc đó. Ghi đè phiên bản sẽ biến chênh lệch có thật thành sai số giả hoặc xóa căn cứ điều tra.
4. Không. Đây là lần xác nhận quản lý gần nhất có căn cứ, không phải đo vị trí hiện tại hay phán quyết pháp lý. Phải ghi riêng vị trí chưa xác minh và để trách nhiệm hợp đồng được xử lý đúng thẩm quyền.
5. Không. Phải tách nghĩa vụ đến hạn, thu từ khách, nộp tiền và kết quả quyết toán, kèm chứng từ cho từng bước. Nếu gộp chúng, báo cáo có thể che khoản đã thu nhưng chưa nộp.
6. Một kiện bảo lưu đã được nhận quản lý nhưng còn điều kiện kiểm tra. Tách chỉ số giúp bố trí nhân lực nhận hàng và xử lý tồn chờ đúng việc, tránh báo cáo đạt tiếp nhận rồi tự cho rằng tất cả có thể đưa đi giao.

</details>

## Checklist nghiệm thu

- [ ] Phân biệt mã đơn, mã kiện, vận đơn, lượt bàn giao và lần giao cuối; truy được quan hệ giữa chúng trong dữ liệu mẫu.
- [ ] Mỗi lượt có bảng kê và phiên bản cụ thể; không thể thay danh sách đã xác nhận mà thiếu dấu vết điều chỉnh.
- [ ] Kiểm tra đúng tổ chức, điểm và quyền người xác nhận trước khi ghi kết quả chuyển giao có hiệu lực.
- [ ] Tổng nhóm trong bảng kê cân bằng với tập dự kiến; kiện ngoài bảng kê không được bù kiện thiếu.
- [ ] Nhận một phần chỉ chuyển bên quản lý cho đúng kiện được nhận; phần còn lại có lý do, người xử lý và hồ sơ theo dõi.
- [ ] Nhận bảo lưu giữ tình trạng bất thường và chặn xử lý tiếp theo đúng điều kiện giải phóng đã duyệt.
- [ ] Gửi lại cùng thông điệp và quét lại khác mã đều không tăng số kiện, tồn hoặc thông báo thành công lần nữa.
- [ ] Sự kiện sai thứ tự giữ hai thời điểm, đúng chặng; bản nhất quán không làm lùi tiến trình, bản mâu thuẫn chuyển xác minh.
- [ ] Đồng bộ ngoại tuyến kiểm tra quyền và phiên bản; giữ giờ nghiệp vụ, mã sự kiện gốc, liên kết ảnh đến muộn và trạng thái chờ phù hợp.
- [ ] Nhận bổ sung tạo lượt mới và liên kết ngoại lệ cũ; kiểm tra lại được báo cáo tại thời điểm trước và sau bổ sung.
- [ ] Bằng chứng giao cuối không lấy từ chữ ký nhận kho; COD chỉ tính phần nghĩa vụ đến hạn, tách thực thu, nộp và quyết toán.
- [ ] Bằng chứng theo kiện mở được với đúng vai trò; không hiển thị thông tin người nhận cuối ngoài nhu cầu bàn giao đã được cho phép.

## Kết luận

Bàn giao xuyên biên giới cần được mô hình hóa như một chuỗi xác nhận có căn cứ ở mức kiện, không phải một nhãn trạng thái chung của vận đơn. BA cần khóa được tập dự kiến theo phiên bản, phân biệt số kiện với số lần quét, tách tiếp nhận vật lý khỏi điều kiện xử lý tiếp, đồng thời giữ lịch sử khi dữ liệu trễ hoặc cần điều chỉnh. Khi kết quả giao hàng và COD cũng được đối chiếu trên đúng phần nghĩa vụ đã phát sinh, hệ thống mới hỗ trợ kho, vận tải và điểm đích cùng giải thích được một sự thật vận hành.

## Tài liệu tham khảo

- [GS1 EPCIS và Core Business Vocabulary](https://www.gs1.org/standards/epcis)  
  Tra cứu mô hình chia sẻ sự kiện truy vết, các chiều sự kiện và từ vựng nghiệp vụ để trao đổi nhật ký giữa kho và vận tải; không coi việc có sự kiện là thay thế cho xác nhận bàn giao theo thỏa thuận.
- [GS1 Logistic Label Guideline, trong thư viện tiêu chuẩn GS1](https://www.gs1.org/standards)  
  Tra cứu nguyên tắc nhãn logistics và định danh đơn vị logistics như SSCC khi thống nhất mã kiện giữa đối tác; ánh xạ mã trong bài là thiết kế minh họa, không mặc định mọi đối tác đã dùng GS1.
- [UNECE UN/CEFACT, Buy-Ship-Pay Reference Data Model](https://unece.org/trade/uncefact)  
  Tra cứu mô hình dữ liệu nghiệp vụ thương mại và vận chuyển để đối chiếu đối tượng hàng, lô, bên tham gia và tài liệu trong luồng liên tổ chức. Đây là nguồn tham chiếu mô hình, không xác lập chính sách nhận một phần, thu hộ hoặc yêu cầu pháp lý của tuyến.
