# Điều chỉnh kế hoạch khi người gửi thay đổi số kiện hoặc giờ sẵn sàng

> Thêm hai kiện không chỉ là sửa một con số, còn lùi giờ sẵn sàng không chỉ là kéo một điểm trên lịch. Mỗi thay đổi phải được kiểm lại theo đúng phần hàng, tải trên từng chặng, các cuộc hẹn bị ảnh hưởng và bằng chứng người đang thực hiện đã nhận chỉ dẫn; kế hoạch mới không được viết lại hàng đã thực nhận.

## Mục tiêu học tập

- Phân biệt tăng số kiện, đổi tổng số kiện, rút phần chưa nhận và thay đổi cấu trúc đóng gói để xác định đúng phạm vi cần điều chỉnh.
- Tính lại tải từng chặng và thời gian phục vụ sau thay đổi giờ sẵn sàng, bao gồm các cuộc hẹn tiếp theo và hạn tiếp nhận tại kho.
- Lập phương án nhận tách hoặc chuyển xe có chấp thuận và xác nhận chỉ dẫn, không tạo hai phân công cạnh tranh cho cùng kiện.
- Đối chiếu phần đã nhận, còn mở, rút trước nhận và phần chờ xác minh khi kết quả ngoại tuyến đến sau yêu cầu thay đổi.
- Viết tiêu chí nghiệm thu bảo toàn lịch sử bàn giao, lần giao, POD và COD khi bản điều chỉnh hoặc kết quả thực hiện được gửi lại.

Bài học tập trung vào quyết định điều phối lấy hàng khi người gửi tăng, giảm số kiện hoặc thay đổi thời điểm có thể bàn giao. Những mã, thời gian, sức chứa, mức thu và quy tắc trong ví dụ là dữ liệu giả định để phân tích nghiệp vụ, không phải cam kết hay giới hạn chung của bất kỳ hãng vận chuyển nào.

## 1. Xác định điều gì đang thay đổi trước khi xếp lại lịch

Một cuộc gọi “đổi thành năm kiện, lấy muộn một chút” thường trộn nhiều thông tin chưa đủ để điều phối. Cần hỏi năm kiện là tổng mới hay năm kiện bổ sung, phần hàng nào đã sẵn sàng, và “muộn” là mốc sớm nhất hay một khoảng giờ mà bên gửi thực sự có người bàn giao.

### 1.1. Bốn đối tượng và hai lớp công việc

| Đối tượng | Ý nghĩa trong bài toán thay đổi | Không được đồng nhất với |
|---|---|---|
| Đơn hàng | Nhu cầu thương mại và phần hàng cần thực hiện | Một lượt xe ghé lấy |
| Kiện hàng | Đơn vị vật lý có mã, kích thước, khối lượng, nội dung và điều kiện xử lý | Một dòng đếm hoặc một lần đọc mã |
| Vận đơn | Phạm vi dịch vụ vận chuyển, liên kết những kiện được chấp nhận | Danh sách hàng chắc chắn đã được hãng nhận |
| Lần giao | Một lượt thực hiện giao cho người nhận, có phạm vi và kết quả | Lần đến người gửi để lấy hàng |
| Lần đến lấy | Một công việc tại điểm gửi theo ngày, khung giờ và phần hàng được giao | Nghĩa vụ lấy toàn bộ mọi kiện của khách |
| Lần bàn giao nhận giữ | Phạm vi kiện bên nhận thực sự chấp nhận, cùng bằng chứng | Phê duyệt kế hoạch hoặc nhân viên bấm nhận việc |

Trong bài này, “lần đến lấy” được dùng riêng để không tăng nhầm số lần giao khi xe phải quay lại người gửi. Một lần đến có thể phục vụ nhiều vận đơn; một vận đơn cũng có thể được nhận qua nhiều lần đến nếu dịch vụ cho phép. Quan hệ đó phải có phạm vi kiện cụ thể.

Tách hai lớp:

- **Nhu cầu và cam kết:** khách muốn gửi phần hàng nào, yêu cầu khi nào và phương án nào đã được chấp thuận.
- **Thực hiện và bằng chứng:** ai đã đến, đã nhận những kiện nào, kiện nào chưa nhận và hiện do ai giữ.

Sửa lớp thứ nhất không tự sửa lớp thứ hai. Khi ba kiện đã được nhận giữ rồi khách giảm số lượng xuống hai, việc cần làm có thể là chặn, trả hoặc chuyển hoàn một kiện, không phải xóa kiện khỏi lịch sử lấy.

### 1.2. Ba loại thời gian cần ghi rõ

| Thông tin | Câu hỏi cần chốt | Ví dụ |
|---|---|---|
| Giờ sẵn sàng | Từ khi nào phần hàng đủ điều kiện để xuất trình, kiểm và bàn giao? | K1, K2 sẵn sàng từ 09:30 |
| Khung phục vụ tại điểm | Bên gửi cho phép xe và nhân sự thực hiện trong khoảng nào? | Có người bàn giao đến 09:50 |
| Cuộc hẹn đã chấp thuận | Hai bên đã thống nhất khoảng thực hiện nào, cho tập kiện nào? | Lần lấy LX-01 tiếp nhận K1, K2 trong 09:30–09:40 |

Ngoài ra còn có giờ xe dự kiến đến, thời lượng kiểm/xếp và giờ phải đến kho tiếp nhận. Đây là các căn cứ lập kế hoạch, không mặc nhiên là lời hứa với khách. Phải định nghĩa khung hẹn yêu cầu **đến trước giờ cuối** hay **hoàn tất bàn giao trước giờ cuối**; hai cách hiểu tạo ra hai kế hoạch khác nhau.

## 2. Mô tả thay đổi bằng phạm vi và phiên bản

Một yêu cầu điều chỉnh có giá trị khi người nhận xử lý lại được nó mà không phải đoán từ câu nhắn ban đầu.

### 2.1. Hồ sơ điều chỉnh tối thiểu

| Nhóm dữ liệu | Cần thể hiện | Lý do vận hành |
|---|---|---|
| Danh tính yêu cầu | Mã thay đổi, khách, người đề nghị và căn cứ quyền | Phân biệt gửi lại với yêu cầu mới, biết ai được quyết định |
| Phạm vi nguồn | Lần lấy, đơn/vận đơn, tập kiện hoặc phần hàng liên quan | Không áp thay đổi lên toàn bộ khách hàng |
| Mốc đang sửa | Phiên bản hiện tại, trạng thái điều phối và bằng chứng đã có | Không sửa trên bản lịch đã bị thay thế |
| Nội dung cũ–mới | Tổng số kiện, tập mã, giờ sẵn sàng theo phần, khung phục vụ | Phân biệt tăng hai kiện với đổi tổng thành hai |
| Thuộc tính tải | Khối lượng, thể tích, kích thước lớn nhất, cách xếp và yêu cầu xử lý | Số kiện giống nhau chưa chắc có cùng nhu cầu xe |
| Ràng buộc liên quan | Hẹn khác, giờ kho nhận, giờ chốt, năng lực xe/người | Không nhận phương án chỉ khả thi ở riêng điểm lấy |
| Kết quả quyết định | Chấp thuận đủ, chấp thuận một phần/phương án khác, từ chối hoặc chờ xác minh | Khách và điều phối cùng biết phần nào còn mở |
| Hiệu lực thực hiện | Bản chỉ dẫn, phạm vi được thu hồi, người nhận và xác nhận | Tránh hai nhân viên cùng đi lấy một phần hàng |

Nếu chưa có mã kiện cuối cùng, có thể giữ phần kế hoạch với định danh tạm đủ để phân biệt nhu cầu và số lượng. Khi hình thành kiện thật phải liên kết được với phần kế hoạch, không tạo thêm nhu cầu chỉ vì vừa có mã nhãn. Không giả định một dòng đơn luôn tương ứng một kiện.

### 2.2. Số lượng tăng hoặc giảm phải giải thích được

- **Tăng:** xác định hàng bổ sung thuộc đơn/vận đơn đang có hay một yêu cầu riêng, có thay nội dung kiện cũ không và COD đã được phân bổ lại theo chính sách chưa.
- **Giảm trước nhận:** nêu mã/phần hàng rút khỏi lần lấy; thu hồi nhãn hoặc phân công liên quan theo quy tắc, không coi đã nhận rồi trả.
- **Giảm sau nhận một phần:** giữ kết quả đã nhận, chỉ sửa phần chưa nhận; nếu muốn lấy lại kiện đã nhận phải mở công việc khác với bằng chứng giao trả.
- **Tách hoặc gộp vật lý:** không coi là thay con số đơn thuần. Cần lịch sử đầu vào–đầu ra, bảo toàn lượng và định danh, rồi mới lập lại phạm vi lấy.

Ví dụ ba kiện dự kiến được đóng lại thành hai kiện lớn hơn vẫn có thể cần xe lớn hơn. Ngược lại, thêm hai kiện rất nhỏ không nhất thiết vượt tải nhưng có thể vượt thời lượng kiểm tại điểm. Không dùng “số kiện giảm” để kết luận “khả năng thực hiện tăng”.

## 3. Kiểm tra lại tính khả thi xuyên toàn tuyến

Quyết định không chỉ hỏi xe có tới điểm A được hay không. Cần kiểm cả phần việc trước A, tại A, sau A và nơi cuối cùng bàn giao hàng vừa lấy.

### 3.1. Tải trên từng chặng

Ghi riêng từng giới hạn áp dụng:

- Khối lượng thực tế chuyên chở và tải còn lại theo cấu hình đã được duyệt.
- Thể tích hoặc diện tích hữu dụng, kèm điều kiện xếp được thực tế.
- Giới hạn từng kiện và yêu cầu thiết bị/nhân sự.
- Ràng buộc tương thích của phần hàng trong cùng chuyến.

Tại một điểm trên tuyến:

`Tải sau điểm = tải trước điểm + hàng thực nhận − hàng đã bàn giao khỏi xe`.

Phép tính phải giữ cùng đại lượng và đơn vị. Kilôgam quy đổi tính cước không thay cho kilôgam tải xe. Một tải đủ tổng mét khối cũng chưa chứng minh kiện dài lọt xe hoặc có thể xếp chung. Nếu chưa đủ kích thước hay cấu hình, kết quả là chờ xác minh, không tự bịa một “hệ số an toàn”.

Khi lập kế hoạch dùng tải dự kiến đã được chấp thuận; khi theo dõi thực hiện dùng tải thực nhận. Không lấy số thực nhận ít hơn để nói phương án ban đầu vốn đã khả thi, và không giữ phần tải đã được thu hồi ở cả hai xe.

### 3.2. Thời gian tại điểm và các hẹn phía sau

Một phép tính đơn giản cho đoạn đi tiếp:

`Bắt đầu phục vụ = thời điểm muộn hơn giữa giờ đến và giờ phần hàng sẵn sàng`.

`Rời điểm = bắt đầu phục vụ + thời lượng kiểm, đối chiếu và xếp hàng`.

Sau đó cộng thời gian đi tới điểm kế tiếp, thời gian chờ cửa/đăng ký nếu có và công việc phải làm tại đó. Các thời lượng là giả định lập kế hoạch có nguồn, không phải kết quả chắc chắn ngoài hiện trường.

Cần kiểm:

1. Giờ sẵn sàng mới có nằm trong thời gian điểm gửi cho phép phục vụ không?
2. Thời lượng có thay theo số kiện, hồ sơ, thiết bị hay số người không?
3. Những điểm sau có còn trong khung hẹn đã chấp thuận không?
4. Xe có tới kho trước hạn tiếp nhận và còn đủ thời gian bàn giao không?
5. Có ảnh hưởng chuyến trục, cam kết giao sau đó hoặc ca làm không?
6. Phần dự phòng đang được dùng đã được xác định rõ hay chỉ là khoảng trống trên bản đồ?

Nếu lùi giờ lấy làm lỡ chuyến kết nối thì phải trình bày tác động đến khách hoặc tìm phương án khác. Không âm thầm đổi ETA rồi coi hạn đã cam kết cũng tự đổi theo.

### 3.3. Ma trận phương án

| Phương án | Điều kiện chấp thuận | Phần phải theo dõi riêng |
|---|---|---|
| Giữ xe, đổi giờ và tải | Toàn tuyến vẫn đạt ràng buộc, người thực hiện nhận được chỉ dẫn | Hẹn cũ bị thay thế và bên liên quan đã biết |
| Đổi thứ tự điểm | Các điểm khác đồng ý khi cần, đường đi và năng lực vẫn phù hợp | Không dùng lịch mới trước khi căn cứ hiệu lực đủ |
| Nhận một phần, quay lại phần còn lại | Dịch vụ cho phép, phần hàng/COD tách được, có owner cho phần còn | Không đóng toàn bộ yêu cầu sau lần lấy đầu |
| Chuyển phần việc sang xe khác | Xe mới đủ năng lực và còn lịch, xe cũ đã được thu hồi đúng phạm vi | Xác nhận nhận việc khác xác nhận nhận hàng |
| Chuyển sang ngày hoặc khung khác | Khách chấp thuận và tác động cam kết đã được làm rõ | Hàng còn ở người gửi, chưa có kết quả lấy |
| Từ chối hoặc chờ bổ sung | Chưa có phương án hợp lệ hoặc thiếu dữ kiện thiết yếu | Lý do, thời hạn phản hồi và người xử lý tiếp |

“Phương án khả thi” chưa bằng “phương án đã được chấp thuận”. Chi phí phát sinh, khả năng tách, thời hạn giao và quyền thay đổi đều phải theo thỏa thuận của dịch vụ cụ thể.

## 4. Chấp thuận và kích hoạt chỉ dẫn mới có kiểm soát

Luồng dưới đây là mô hình nghiệp vụ, không phải triển khai kỹ thuật hay một tập trạng thái bắt buộc cho mọi doanh nghiệp.

```mermaid
flowchart TD
    A["Nhận thay đổi có phạm vi và phiên bản"] --> B["Đối chiếu phần hàng và bằng chứng thực hiện"]
    B --> C["Tính lại tải, thời gian và kết nối kho"]
    C --> D{"Có phương án phù hợp?"}
    D -->|Chưa| E["Ghi lý do, giao người chốt phương án khác"]
    D -->|Có| F["Trình điều kiện và phần việc được đổi"]
    F --> G["Ghi nhận chấp thuận đúng thẩm quyền"]
    G --> H["Thu hồi hoặc thay chỉ dẫn cũ đúng phạm vi"]
    H --> I{"Người thực hiện xác nhận được chỉ dẫn?"}
    I -->|Chưa| J["Giữ trạng thái chờ, xử lý liên lạc hoặc chuyển cấp"]
    J --> I
    I -->|Có| K["Thực hiện kiểm nhận từng kiện"]
    K --> L["Đối chiếu đã nhận, chưa nhận và phần đã rút"]
    L --> M["Lập việc tiếp theo và lưu lịch sử"]
    E --> M
```

### 4.1. Phân biệt các mức xác nhận

- Điều phối đã duyệt phương án: có căn cứ nội bộ để đề xuất hoặc thực hiện trong phạm vi quyền.
- Khách đã chấp thuận: xác nhận điều kiện dịch vụ mà họ có quyền quyết định.
- Nhân viên đã nhận chỉ dẫn: đã biết tập kiện và lịch hiện hành của mình.
- Bên gửi và nhân viên đã xác nhận bàn giao: có kết quả nhận giữ thực tế theo phạm vi kiểm.

Không dùng một dấu “đã gửi thông báo” thay cho cả bốn mức. Nếu chính sách cho phép kích hoạt theo cách khác ngoài xác nhận điện tử, phải chỉ rõ loại căn cứ và người chịu trách nhiệm, không suy rằng máy chủ gửi thành công là người ngoài hiện trường đã biết.

### 4.2. Thu hồi phần việc không đồng nghĩa xóa nhiệm vụ

Khi chuyển K3 từ xe X sang xe Y, hồ sơ cần thể hiện X không còn được lấy K3 từ mốc nào, Y được giao K3 theo căn cứ nào và hàng chưa được bàn giao hay đã ở X. Nếu K3 đã ở X thì giao lại công việc cho Y không chuyển nhận giữ: còn phải có lần bàn giao vật lý X → Y hoặc phương án giữ X.

Nếu không thể xác nhận tình trạng xe cũ do mất kết nối, không được tự mở một lệnh lấy cạnh tranh để “chắc chắn có người làm”. Cần kiểm liên lạc, bằng chứng gần nhất và biện pháp tạm đúng thẩm quyền; thông báo rõ phần kết quả chưa chắc chắn.

## 5. Thực nhận một phần và dữ liệu đến muộn

### 5.1. Khép được lượng mà không che phần còn mở

Ở cùng một phiên bản phạm vi, đối chiếu các tập không giao nhau:

`Phạm vi yêu cầu = đã nhận giữ + còn phải lấy + đã rút hợp lệ trước nhận`.

Đây là cách kiểm quản lý phần việc, không phải công thức cộng trạng thái của mọi lịch sử. Một kiện đang chờ xác minh nhận giữ phải có cờ hoặc tập đối chiếu riêng theo mô hình, không ép vào “đã nhận” chỉ để tổng khớp. Kiện giao trả sau nhận vẫn nằm trong lịch sử đã nhận và có giao dịch trả riêng, không đổi thành rút trước nhận.

Khi một lần lấy nhận 2/3 kiện, kết quả phải chỉ ra hai mã nhận, mã không nhận, lý do và bên đang giữ. Lập lịch lại cho phần còn phải lấy, không đặt lại một yêu cầu đầy đủ ba kiện. Nếu chỉ có kết quả đếm mà thiếu mã, chưa đủ căn cứ để tùy ý chọn mã nào đã nhận.

### 5.2. Trùng bản tin, sai thứ tự và mất mạng

| Tình huống | Cách xử lý nghiệp vụ | Điều phải ngăn |
|---|---|---|
| Gửi lại cùng yêu cầu thay đổi | Nhận diện cùng ý định/phiên bản, trả kết quả đã biết hoặc trạng thái đang xử lý | Sinh lịch lấy mới, cấp thêm tải hoặc tính thêm phí chỉ vì gửi lại |
| Cùng mã thay đổi nhưng nội dung khác | Giữ bản gốc, ghi xung đột và yêu cầu xác minh | Coi bản tới sau luôn là bản sửa hợp lệ |
| Bản lịch cũ đến sau xác nhận nhận hàng | Giữ lịch sử, kiểm hiệu lực; không thay kết quả thực nhận đã có căn cứ | Kéo kiện về “chờ lấy” hoặc giao lại cho xe khác |
| Kết quả nhận ngoại tuyến tải lên sau yêu cầu giảm số kiện | Đối chiếu thời điểm sự việc, chỉ dẫn có hiệu lực và bằng chứng | Xóa kiện thực tế đã nhận hoặc áp hồi tố yêu cầu giảm |
| Nhân viên quét lại cùng kiện | Lưu dấu vết và phân biệt bản gửi lại với lần kiểm mới | Tăng số kiện đã nhận hoặc đếm thêm lần đến |
| Chưa biết hàng có được nhận trong thời gian mất mạng | Mở việc xác minh, giao owner và chặn hành động cạnh tranh nếu cần | Tự ghi chắc chắn đã nhận hoặc chắc chắn chưa nhận |

Cần giữ riêng thời điểm nguồn báo sự việc xảy ra, thời điểm hệ thống tiếp nhận và thời điểm chấp nhận kết luận. Giờ trên thiết bị cũng có thể sai; không chỉ sắp theo thời gian khai báo rồi tự áp mọi kết quả. Những mâu thuẫn phải được giải quyết bằng phạm vi, thẩm quyền và bằng chứng.

## 6. Ví dụ hoàn chỉnh: tăng số kiện và lùi giờ sau khi đã phân tuyến

### 6.1. Dữ kiện và quy tắc đã chốt

Tất cả thời điểm cùng ngày D0, múi giờ UTC+07, trừ phần giao/COD ghi D1, D2. Khung hẹn trong ví dụ yêu cầu **hoàn tất kiểm và bàn giao trong khung**.

- Tại A, đơn `DH-66`, vận đơn `VD-66` có K1, K2, K3; mỗi kiện 10 kg và 0,10 m³. Lịch gốc `LX-01` dự kiến nhận đủ trong 09:20–09:40, xe X đến 09:25, phục vụ 10 phút.
- X có sức chứa đã duyệt 100 kg và 1,50 m³; đang chở 40 kg, 0,50 m³ từ điểm trước, không dỡ hàng trước khi về kho.
- Sau A, X đến B: đi 20 phút, phục vụ 10 phút, nhận 20 kg và 0,20 m³; B cho hoàn tất bàn giao trong 09:45–10:10.
- Từ B về kho mất 25 phút; hạn đến quầy nhận là 10:50. Thời lượng đi/kiểm là giả định kế hoạch, không phải tốc độ hoặc định mức chung.
- Chính sách cho phép chia phần lấy qua hai xe nhưng mỗi kiện chỉ có một phân công có hiệu lực. Phần bổ sung phải được khách xác nhận là nhu cầu nào trước khi cấp dịch vụ.

Lịch gốc của X đạt: A 09:25–09:35, B 09:55–10:05, về kho 10:30. Tải sau A là 70 kg/0,80 m³; sau B là 90 kg/1,00 m³.

### 6.2. Yêu cầu mới và phương án bị loại

09:05, người có quyền của khách gửi `DC-66/r2`: tổng năm kiện, sẵn sàng từ 09:50. K4, K5 mỗi kiện 15 kg/0,15 m³; khách xác nhận đây là đơn bổ sung `DH-67`, vận đơn `VD-67`, không đóng lại ba kiện cũ.

Nếu X lấy cả năm trong một lần, dự kiến phục vụ 15 phút:

| Điểm kiểm | Tính toán | Kết luận |
|---|---|---|
| A | Bắt đầu 09:50, kết thúc 10:05 | Không còn khớp hẹn gốc; cần phương án mới |
| B | Đến 10:25, xong 10:35 | Vượt giờ hoàn tất 10:10 |
| Kho | Đến 11:00 | Vượt hạn đến 10:50 |
| Tải sau A | 40 + 30 + 30 = 100 kg; 0,50 + 0,30 + 0,30 = 1,10 m³ | Vừa giới hạn khối lượng, chưa vi phạm ở riêng A |
| Tải sau B | 100 + 20 = 120 kg; 1,10 + 0,20 = 1,30 m³ | Vượt 100 kg dù thể tích còn trong giới hạn |

Không chấp thuận r2 chỉ vì tải sau A vừa đủ. Cũng không tự bỏ điểm B hoặc yêu cầu nhân viên thu thêm tiền để coi vượt tải là hợp lệ.

### 6.3. Phương án được chấp thuận và phân công

09:12, khách cho biết K1, K2 có thể bàn giao từ 09:30; K3, K4, K5 từ 10:00. Khách chấp thuận phương án r3; điều phối kiểm và duyệt:

| Lần lấy | Phạm vi | Xe và kế hoạch | Kiểm khả thi |
|---|---|---|---|
| LX-01/r3 | K1, K2 | X đến 09:25, chờ đến 09:30; kiểm/xếp 8 phút | B 09:58–10:08, kho 10:33; tải cuối 80 kg/0,90 m³ |
| LX-02/r1 | K3, K4, K5 | Y đến A 10:15; phục vụ 12 phút; đi kho 25 phút | Y rỗng, sức chứa 80 kg/1,00 m³; dự kiến nhận 40 kg/0,40 m³, kho 10:52 trước hạn 11:10 của lịch Y |

Hạn quầy nhận 11:10 của Y là điều kiện đã được kho xác nhận riêng, không phải tự lấy hạn mới để cứu phương án X. Phạm vi khách phải chấp thuận gồm nhận tách và tác động dịch vụ nếu có; trong tình huống này không đổi phí hoặc hạn giao đã chốt.

Điều phối phát bản chỉ dẫn 09:15. Y xác nhận 09:16; X tạm mất kết nối và xác nhận bản mới 09:18, trước lúc tới A. Hồ sơ giữ việc thu hồi K3 khỏi LX-01 và quyền lấy K3 của LX-02. Không dùng trạng thái “đã gửi 09:15” làm bằng chứng X đã biết từ 09:15.

### 6.4. Thực nhận không hoàn toàn như kế hoạch

| Mốc | Sự việc và căn cứ | Kết quả được chấp nhận |
|---|---|---|
| 09:30–09:38 | A và X xác nhận nhận K1, K2 theo bảng kê BK-X | LX-01 nhận 2/2; không nhận K3, K4, K5 |
| 09:58–10:08 | X hoàn thành B như dự kiến | Chặng sau B có 80 kg/0,90 m³; không tính tải của Y vào X |
| 10:15 | Y tới A; K3, K4 sẵn sàng, K5 chưa đóng xong | Kiểm đúng hai kiện; K5 vẫn do A giữ, chưa được Y nhận |
| 10:23 | Hai bên xác nhận BK-Y nhận K3, K4; Y đang ngoại tuyến | LX-02 nhận 2/3; 25 kg/0,25 m³, phần K5 còn mở |
| 10:25 | Khách đề nghị K5 sẵn sàng từ 12:00 | Chỉ là yêu cầu mới, không tự có lịch lấy thứ ba |
| 10:35 | Y tải kết quả BK-Y lên; hệ thống kiểm và chấp nhận | Ghi sự việc 10:23 với mốc biết 10:35, không ghi nhận hàng lúc 10:35 |
| 10:36 | Bản “Y đã nhận việc” lúc 09:16 đến thêm lần nữa | Giữ lịch sử/loại tác động trùng; không hạ kết quả nhận hàng |
| 10:40 | Sau trao đổi, khách rút K5 trước nhận; điều phối xác nhận phần rút, thu hồi lịch/nhãn chưa dùng | K5 rút hợp lệ, A giữ; không có việc hàng đã nhận rồi hoàn |

Y thực tế rời A 10:23, tới kho 10:48. Không sửa lịch dự kiến 10:27/10:52 thành “đã luôn dự kiến sớm hơn”; giữ cả phương án và kết quả để giải thích sai khác.

Tại mốc 10:30, trung tâm chưa có BK-Y nên không được khẳng định chắc chắn K3, K4 đã nhận dựa trên dự kiến. Sau 10:35, có thể chấp nhận và báo hồi cứu sự việc 10:23. Báo cáo theo “đã biết tại 10:30” phải giữ được giới hạn dữ liệu cũ.

### 6.5. Sản phẩm đầu ra: bảng khép phạm vi và việc tiếp theo

| Nhóm | Dự kiến sau bổ sung | Đã nhận giữ | Còn phải lấy sau 10:40 | Rút trước nhận | Kết luận |
|---|---:|---:|---:|---:|---|
| DH-66 / VD-66 | K1, K2, K3: 3 | 3 | 0 | 0 | Đủ phần lấy; chưa tự coi giao thành công |
| DH-67 / VD-67 | K4, K5: 2 | 1 | 0 | 1 | Nhận một kiện, rút một kiện có căn cứ |
| Tổng tại A | 5 | 4 | 0 | 1 | 5 = 4 + 0 + 1; không cộng số lượt quét |

Ở mốc 10:35 trước quyết định rút, đối chiếu phải là 5 = 4 đã nhận + 1 còn phải lấy + 0 đã rút. Hai bảng ở hai mốc khác nhau không mâu thuẫn nếu hồ sơ chỉ ra đúng phiên bản và quyết định.

Các đầu ra cần bàn giao cho vận hành gồm:

1. Lịch X/Y đã chấp thuận, tập kiện từng lần lấy, tải dự kiến và giờ kho nhận tương ứng.
2. Bản chỉ dẫn, xác nhận X/Y, phạm vi công việc cũ đã bị thay và lịch sử chưa kết nối.
3. BK-X, BK-Y, kết quả từng kiện và nơi giữ gần nhất đã được xác nhận.
4. Quyết định rút K5, căn cứ khách, việc thu hồi phân công/nhãn và xác nhận chưa nhận giữ.
5. Danh sách tác động đến các hệ thống hoặc đối tác cùng owner xác nhận, không đóng chỉ vì trung tâm đã sửa xong.

### 6.6. Theo dõi POD và COD không trộn với kết quả lấy

Phân bổ COD được khách chấp thuận: K1 200.000, K2 300.000, K3 100.000 thuộc DH-66; K4 250.000, K5 150.000 thuộc DH-67. Tổng kế hoạch sau bổ sung là 1.000.000 đồng; phần bốn kiện đã nhận là 850.000 đồng, không phải thực thu.

D1, K1, K2, K4 giao có POD đúng phạm vi, thực thu tổng 750.000 đồng. K3 có lần giao không thành công, chưa thu 100.000; K5 chưa từng được hãng nhận và đã rút, không có khoản phải nộp từ COD 150.000. D1, quỹ xác nhận nhận 740.000 từ những khoản thu nói trên, nên mở chênh nộp **10.000 đồng**. Không gọi 100.000 chưa thu của K3 hoặc 150.000 K5 là thiếu nộp.

D2, K3 giao lại thành công và thu 100.000; đó là kết quả của lần giao mới, không phải lần lấy mới. Tổng thực thu của bốn kiện thành 850.000, còn kết quả nộp và chuyển chủ hàng phải đối chiếu theo bảng kê riêng. Bản gửi lại POD D1 không tăng tổng thu. Không xóa việc giao thành công để làm khớp bảng kê thiếu tiền.

**Vì sao chọn cách thiết kế này?**

- Tách phạm vi ba kiện gốc với hai kiện bổ sung giúp không hủy nhầm nhu cầu cũ hoặc thu COD hai lần.
- Tính tải và thời gian xuyên cả B/kho loại được phương án “đủ xe ở A” nhưng thất bại ở chặng sau.
- Xác nhận chỉ dẫn trước thực hiện ngăn hai xe cùng nhận K3, trong khi BK-X/BK-Y mới là căn cứ nhận giữ.
- Lượng chưa nhận có owner và quyết định rút riêng nên không bị che bởi việc LX-01 đã hoàn tất.
- Ghi riêng hàng và tiền giúp kế hoạch lấy thay đổi mà không biến tiền dự kiến thành thực thu hoặc tự xóa chênh nộp.

## 7. Quy tắc nghiệm thu cho thay đổi kế hoạch

| Mã | Điều kiện kiểm | Kết quả đạt |
|---|---|---|
| NT-01 | Khách nói “thêm hai kiện” | Phân biệt tổng mới/tăng thêm, nêu phần hàng và quan hệ với đơn/vận đơn |
| NT-02 | Tăng kiện nhưng thiếu cân/kích thước cần thiết | Chờ dữ liệu hoặc phương án đo kiểm, không tự nhận tải bằng đếm kiện |
| NT-03 | Giờ sẵn sàng vượt khung phục vụ | Không giữ cuộc hẹn cũ như đã khả thi; có phương án và chấp thuận mới |
| NT-04 | Giữ X lấy đủ năm trong ví dụ | Bị loại do vượt tải sau B và lỡ mốc B/kho, dù tải sau A bằng giới hạn |
| NT-05 | Chuyển K3 sang Y | Không có hai phân công cạnh tranh cùng hiệu lực; giữ dấu vết thu hồi và xác nhận |
| NT-06 | Một xe nhận 2/3 | Hai mã nhận có bằng chứng; mã còn lại có lý do, người giữ và công việc tiếp theo |
| NT-07 | Giảm kiện sau khi hàng đã nhận | Không xóa nhận giữ; mở quy trình chặn/trả/hoàn phù hợp nếu cần |
| NT-08 | Gửi lại cùng DC-66 và BK-Y | Không tạo thêm lịch, lượt nhận, kiện hoặc khoản thu |
| NT-09 | Bản lịch cũ tới muộn | Lưu lịch sử, không ghi đè kết quả nhận giữ đã được chấp nhận |
| NT-10 | Trung tâm chốt 10:30 trước khi có BK-Y | Phân biệt chưa đủ dữ liệu với kết quả hồi cứu sau 10:35 |
| NT-11 | Rút K5 10:40 | Có căn cứ trước nhận; tổng 5 tách thành 4 nhận và 1 rút, không gọi là hoàn |
| NT-12 | Quỹ nhận 740.000 so với 750.000 thực thu D1 | Mở chênh 10.000; không sửa kế hoạch hay POD để làm cân tiền |

Các mã trên là ví dụ kiểm thử yêu cầu nghiệp vụ. Khi áp vào doanh nghiệp, cần chốt chính sách thực tế, thẩm quyền và loại chứng từ, không nhập nguyên ngưỡng của tình huống thành quy định vận hành.

## Lỗi thường gặp và cách sửa

| Cách làm sai | Hệ quả | Cách sửa cụ thể |
|---|---|---|
| Sửa tổng kiện mà không giữ danh sách/phạm vi | Xe lấy lại kiện đã nhận hoặc bỏ sót phần bổ sung | Gắn từng phần thay đổi với nhu cầu và mã kiện khi có; khép tập nhận/chưa nhận/rút |
| Coi giờ sẵn sàng mới là lịch đã chốt | Khách tưởng sẽ có người tới, điều phối chưa có xe | Tách đề nghị, phương án, chấp thuận và chỉ dẫn có hiệu lực |
| Chỉ kiểm tải ở điểm có thay đổi | Xe vượt tải sau điểm tiếp theo hoặc lỡ kho | Tính lại từng chặng và các cuộc hẹn/kết nối bị ảnh hưởng |
| Dùng kg quy đổi cước làm tải xe | Đánh giá sai khả năng chuyên chở | Giữ riêng khối lượng thật, thể tích và cơ sở cước; dùng đúng đại lượng cho quyết định |
| Điều xe mới khi xe cũ chưa rõ kết quả | Hai xe cùng nhận hàng hoặc cùng đòi bàn giao | Xác minh phạm vi đã thực hiện, thu hồi chỉ dẫn và chốt quyền tiếp tục |
| Đóng yêu cầu khi lần lấy đầu báo xong | Phần chưa sẵn sàng mất owner và không được lấy tiếp | “Xong lần đến” khác “đủ nhu cầu”; tạo việc còn lại hoặc quyết định rút cụ thể |
| Xóa kiện đã nhận khi khách giảm số lượng | Mất lịch sử nhận giữ, không biết ai đang giữ | Bảo toàn nhận thực tế; xử lý trả/chặn/hoàn bằng nghiệp vụ tiếp theo |
| Gộp thu hộ kế hoạch với thực thu/nộp | Coi hàng chưa giao là thiếu tiền hoặc ghi thu trùng | Liên kết khoản thu với kiện/lần giao/POD, đối chiếu bảng kê theo phạm vi và kỳ |

## Bài thực hành

### Bài 1 — Lùi giờ nhưng xe vẫn còn tải

Xe có sức chứa 120 kg, đang chở 30 kg. A dự kiến nhận 20 kg, phục vụ 10 phút, giờ sẵn sàng 08:50; xe tới 08:55. Từ A đến B mất 20 phút; B phục vụ 10 phút và phải hoàn tất trước hoặc đúng 09:40. Sau B nhận thêm 25 kg. Khách A đổi giờ sẵn sàng thành 09:15; điểm A vẫn cho phục vụ đến 09:40. Không đổi thời lượng hoặc đường đi.

Yêu cầu: lập bảng giờ cũ/mới của A và B, tải sau B, kết luận vì sao giữ nguyên tuyến có hoặc không đạt. Nêu hai dữ kiện cần chốt trước khi chọn phương án đổi thứ tự hoặc chuyển xe; không tự giả định B đồng ý đổi hẹn.

### Bài 2 — Nhận một phần rồi người gửi giảm tổng

Lần `L-21` có K21, K22, K23, K24. K21, K22 đã được hai bên xác nhận nhận giữ lúc 10:05, kết quả tải lên 10:25. Lúc 10:10 khách yêu cầu “đổi thành ba kiện”, không nêu kiện rút; trung tâm chưa có kết quả ngoại tuyến. Lúc 10:30 khách xác nhận muốn rút K24 chưa bàn giao, K23 vẫn sẵn sàng lúc 13:00; chưa có lịch lấy mới được chấp thuận.

Yêu cầu: lập kết luận tại 10:15 và sau 10:30 theo tập đã nhận/còn lấy/rút; chỉ ra điều chưa được tự khẳng định. Viết hai tiêu chí nghiệm thu khi kết quả 10:05 gửi lại.

### Bài 3 — Chuyển phần việc, giao lại và COD

Đơn D31 có A31, B31; COD phân bổ tương ứng 400.000 và 200.000 đồng. Khách tăng thêm C31 thuộc đơn D32, COD 300.000; đã chấp thuận tạo phần bổ sung riêng. Xe X xác nhận nhận A31 lúc 09:10. B31 chưa sẵn sàng nên điều phối chuyển B31/C31 sang Y, có xác nhận thu hồi/chấp nhận chỉ dẫn trước thực hiện. Y nhận B31 lúc 11:00, C31 không có tại điểm và vẫn do người gửi chịu trách nhiệm chuẩn bị. D1, A31 giao thành công thu 400.000; B31 lần giao đầu thất bại; quỹ nhận 390.000 của khoản A31. D2 B31 giao lại thu 200.000. C31 chưa được nhận giữ hoặc giao.

Yêu cầu: dựng bảng liên kết hai lần lấy với ba kiện; lập phần việc còn mở, phân biệt số lần lấy với số lần giao; tính chênh nộp D1 và tổng thực thu đến D2. Viết ba quy tắc ngăn tạo nghĩa vụ trùng khi các kết quả gửi lại.

### Bài 4 — Tính lại tuyến và xử lý đề nghị rút đến trước kết quả ngoại tuyến

Tại A có P1, P2 thuộc đơn D41, mỗi kiện 10 kg; P3 thuộc đơn bổ sung D42 đã được chấp thuận, nặng 20 kg. X đang chở 30 kg, sức chứa 70 kg và không dỡ trước khi về kho. X đến A 08:30. Khách đề nghị cả ba kiện sẵn sàng 08:45; nếu nhận cả ba thì phục vụ 15 phút. Từ A đến B mất 20 phút; B phục vụ 10 phút, nhận thêm 15 kg và phải hoàn tất trước hoặc đúng 09:20. B về kho mất 20 phút; hạn đến kho của X là 10:00. Các kiện đã được xác minh phù hợp về thể tích, kích thước và điều kiện xử lý; mọi thời điểm cùng ngày, UTC+07.

Phương án thay thế đã được khách, điều phối và nhân viên chấp thuận trước thực hiện: P1, P2 sẵn sàng từ 08:35, X phục vụ hai kiện trong 8 phút; Y rỗng, sức chứa 30 kg, được giao riêng P3, tới A 09:05, phục vụ 5 phút, đi kho 20 phút, hạn đến kho 09:40. Không có điểm khác trên tuyến Y. X và A xác nhận nhận P1, P2 lúc 08:43; trung tâm chấp nhận kết quả 08:50. Y và A xác nhận nhận P3 lúc 09:10 theo chỉ dẫn hợp lệ, nhưng Y ngoại tuyến, trung tâm nhận và chấp nhận bằng chứng lúc 09:20.

09:15, người có quyền của khách gửi r4 đề nghị rút P2, P3; đề nghị chưa được duyệt hoặc kích hoạt tại hiện trường. Tại 09:15 trung tâm chưa biết kết quả nhận P3. Sau 09:20 khách vẫn muốn lấy lại hai kiện này. Không có giao trả thực tế nào trong bộ dữ liệu. Cùng bằng chứng nhận P3 được gửi lại lần nữa lúc 09:21.

Yêu cầu:

- Lập bảng giờ và tải cho phương án X nhận cả ba, rồi cho phương án X/Y nhận tách; kết luận đạt hoặc không đạt từng ràng buộc.
- Lập bảng quyết định tại 09:15 và sau 09:20 cho P1, P2, P3: nhận giữ đã biết, điều chưa chắc chắn, khả năng rút trước nhận và công việc tiếp theo.
- Nêu cách khép ba kiện sau 09:20 và viết ba tiêu chí nghiệm thu về bản tin gửi lại, đề nghị rút muộn và báo cáo theo mốc dữ liệu.

<details>
<summary>Đáp án gợi ý Bài thực hành 1–4</summary>

1. **Bài 1 — Đủ tải nhưng không đạt thời gian:** lịch cũ A 08:55–09:05, B 09:25–09:35; lịch mới A 09:15–09:25, B 09:45–09:55. Tải sau B vẫn 75 kg nhưng B vượt hạn 15 phút. Cần kiểm giờ/cam kết các điểm, đường đi theo thứ tự mới hoặc năng lực và khả dụng xe thay; đủ tải không cứu được vi phạm giờ.

   | Điểm kiểm | Lịch cũ | Giữ tuyến sau đổi giờ |
   |---|---|---|
   | A | 08:55–09:05 | 09:15–09:25 |
   | B | 09:25–09:35 | 09:45–09:55 |
   | Tải sau B | 30 + 20 + 25 = 75 kg | 75 kg, vẫn dưới 120 kg |
   | Kết luận | B hoàn tất trước 09:40 | B hoàn tất trễ 15 phút, phương án không đạt |

   Hai nhóm dữ kiện cần chốt là khung giờ/đường đi nếu đổi thứ tự, và khả dụng/tải/điều kiện tiếp cận nếu chuyển xe. Không có dữ kiện đó thì chưa được tuyên bố một phương án thay thế khả thi hay tự đổi cam kết B.

2. **Bài 2 — Khép phạm vi sau nhận tách:** tại 10:15 phải xác minh phạm vi giảm và kết quả thực hiện, không tự chọn K24 hay xóa một kiện trên xe. Sau khi chấp nhận bằng chứng cùng quyết định rút: bốn kiện nguồn = hai đã nhận + K23 còn phải lấy + K24 rút trước nhận. Mốc 13:00 chỉ là giờ sẵn sàng, chưa thành cuộc hẹn. Gửi lại cùng kết quả không làm số nhận thành bốn hoặc tạo thêm lần đến.

   | Mốc dữ liệu | K21, K22 | K23 | K24 |
   |---|---|---|---|
   | 10:15, trung tâm chưa có kết quả nhận | Chờ xác minh phần đã được thực hiện; không phủ nhận nhận thực tế | Chưa rõ phạm vi khách muốn giữ hoặc rút | Chưa được tự chọn làm kiện rút |
   | Sau 10:30, bằng chứng và phần rút đã được chấp nhận | Hai kiện đã nhận lúc 10:05, không sửa mốc thành 10:25 | Một kiện còn phải lấy; giờ sẵn sàng 13:00 chưa phải hẹn | Rút trước nhận có căn cứ, người gửi còn giữ |

   Hai tiêu chí: gửi lại cùng kết quả 10:05 vẫn chỉ có hai kiện nhận và một kết quả bàn giao; bản tin cũ không phục hồi K24 vào lịch đã thu hồi hay xóa phần K23 còn phải lấy. Báo cáo tại 10:15 vẫn giữ giới hạn dữ liệu khi đó, còn bảng hồi cứu có thể giải thích sự việc 10:05 sau khi bằng chứng đến.

3. **Bài 3 — Tách công việc lấy, giao và tiền:** X nhận một kiện, Y nhận một kiện; C31 còn chờ phương án, không coi đã nhận theo việc giao Y. D1 thực thu 400.000, thiếu nộp 10.000; không cộng 200.000 chưa thu của B31 hay 300.000 C31 vào thiếu nộp. Đến D2 thực thu 600.000, đối soát khoản D2 và chuyển chủ hàng còn cần bảng kê. Chặn nhận giữ trùng theo đúng kết quả, không tạo lượt giao mới từ bản gửi lại và không ghi thu lại từ POD đã được nhận diện.

   | Phạm vi | Lần lấy và căn cứ | Kết quả giao/tiền được nêu | Việc còn mở |
   |---|---|---|---|
   | A31 / D31 | X nhận lúc 09:10 | D1 giao và thu 400.000; quỹ nhận 390.000 | Chênh nộp 10.000, xử lý và chuyển chủ hàng theo hồ sơ riêng |
   | B31 / D31 | Y nhận lúc 11:00 | D1 một lần giao thất bại; D2 một lần giao mới thành công, thu 200.000 | Đối soát khoản D2 chưa có dữ liệu để kết luận |
   | C31 / D32 | Giao việc cho Y nhưng không nhận kiện | Chưa có kết quả giao hoặc thực thu 300.000 | Người gửi chuẩn bị; điều phối chốt phương án lấy tiếp |

   Có hai lần lấy trong bộ dữ liệu, không tạo lần lấy mới khi B31 giao lại. Dữ liệu giao gồm một lần thành công của A31 và hai lần của B31; số lượt gửi bản tin không làm tăng các lần đó. Ba quy tắc chống trùng phải ràng buộc đúng kết quả bàn giao, danh tính lần giao và khoản thu gắn POD, thay vì chỉ so các giá trị tổng tiền.

4. **Bài 4 — Toàn tuyến và kết quả biết muộn:**

   | Phương án / điểm | Thời gian | Khối lượng trên xe sau nhận | Kết luận |
   |---|---|---:|---|
   | X nhận đủ ba tại A | 08:45–09:00 | 30 + 10 + 10 + 20 = 70 kg | Riêng A vừa giới hạn tải |
   | X nhận đủ ba rồi tới B | 09:20–09:30 | 70 + 15 = 85 kg | Vượt 70 kg và quá hạn B 10 phút; không đạt |
   | X nhận đủ ba về kho | 09:50 | 85 kg nếu vẫn nhận B | Đến trước 10:00 không khắc phục hai vi phạm trước đó |
   | X chỉ nhận P1, P2 tại A | 08:35–08:43 | 50 kg | Chờ hàng sẵn sàng rồi phục vụ đúng phạm vi |
   | X sau đó tại B / kho | B 09:03–09:13; kho 09:33 | 65 kg | Đạt hạn B, hạn kho và tải |
   | Y nhận P3 / kho | A 09:05–09:10; kho 09:30 | 20 kg | Đạt 30 kg và hạn 09:40 |

   | Kiện | Kết luận theo dữ liệu trung tâm tại 09:15 | Kết luận sau chấp nhận bằng chứng lúc 09:20 | Xử lý r4 |
   |---|---|---|---|
   | P1 | Đã nhận 08:43, không nằm trong đề nghị rút | Giữ nguyên kết quả nhận | Không thay đổi |
   | P2 | Đã nhận 08:43, không còn là phần có thể rút trước nhận | Giữ nguyên nhận giữ | Nếu khách muốn lấy lại, mở việc chặn/trả phù hợp; chưa có giao trả |
   | P3 | Có phân công hợp lệ nhưng kết quả nhận chưa biết chắc; cần xác minh, không tự tạo xe lấy cạnh tranh | Đã nhận 09:10 theo bằng chứng, không phải nhận lúc 09:20 | Không xóa nhận giữ hoặc đổi thành rút trước nhận; xử lý mong muốn lấy lại bằng công việc tiếp theo |

   Sau 09:20, nguồn ba kiện khép thành **3 đã nhận + 0 còn phải lấy + 0 rút trước nhận**. Đây là kết quả nhận giữ, không chứng minh ba kiện đã giao hay mọi công việc chặn/trả đã kết thúc. Tại 09:15 phải ghi hai kiện nhận đã biết và một phần chờ xác minh, không ép P3 vào một kết quả chắc chắn chỉ để hoàn thành báo cáo.

   Ba tiêu chí nghiệm thu: (a) bản gửi lại 09:21 không tạo nhận giữ/lần đến thứ hai cho P3; (b) r4 đến trước dữ liệu đồng bộ nhưng sau nhận thực tế không xóa lịch sử P2/P3 hoặc tạo giao trả chưa xảy ra; (c) xem báo cáo “đã biết tại 09:15” vẫn thấy giới hạn bằng chứng lúc đó, trong khi báo hồi cứu nêu được nhận P3 lúc 09:10 và chấp nhận lúc 09:20. Mỗi việc chặn/trả cần người chịu trách nhiệm, xác nhận phạm vi và bằng chứng riêng, không đóng chỉ vì điều phối đã ghi đề nghị.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao “đổi thành năm kiện” cần được làm rõ khác với “thêm năm kiện” trước khi cấp lịch và COD?
2. Nếu tải xe sau điểm đang điều chỉnh vừa bằng giới hạn, đã đủ kết luận cả tuyến khả thi chưa? Cần kiểm thêm gì?
3. Khách đã đồng ý nhận tách nhưng xe cũ chưa xác nhận chỉ dẫn mới: điều gì còn thiếu trước khi giao phần đó cho xe khác thực hiện?
4. Khi một lần lấy nhận 2/3 kiện, vì sao không được đóng luôn toàn bộ nhu cầu hoặc tạo lại yêu cầu đầy đủ ba kiện?
5. Một bằng chứng nhận giữ đến hệ thống sau đề nghị giảm số kiện có tự làm việc nhận giữ mất hiệu lực không? Căn cứ quyết định là gì?
6. Tại sao tiền COD của kiện chưa giao không được cộng vào chênh thiếu nộp của nhân viên đã thu tiền từ kiện khác?

<details>
<summary>Đáp án gợi ý Câu hỏi tự kiểm tra 1–6</summary>

1. “Đổi thành” nói về tổng còn hiệu lực, còn “thêm” nói về phần tăng so với nguồn đang có. Phải xác định phần hàng, kiện gốc và phần bổ sung thuộc đơn/vận đơn nào; nếu chỉ tăng một con số có thể cấp dịch vụ hoặc phân bổ COD trùng cho nghĩa vụ cũ.
2. Chưa đủ. Phải kiểm tải từng chặng sau các điểm nhận/dỡ, thể tích/kích thước và khả năng xếp thực tế, giờ phục vụ các điểm tiếp theo, thời gian đi cùng hạn kho/ca/chuyến kết nối. Đủ tải ở A không cứu được vượt tải hay lỡ hẹn sau B.
3. Còn thiếu căn cứ thu hồi/thay quyền thực hiện của xe cũ và xác nhận hiệu lực đối với phần chuyển. Chấp thuận của khách không chứng minh nhân viên đã biết hay kiện chưa được nhận; cần xác minh thực hiện trước khi mở công việc có khả năng cạnh tranh.
4. Phần thứ ba vẫn cần bên giữ, lý do và người chốt phương án tiếp. Đóng toàn bộ làm mất phần còn mở, còn tạo lại đủ ba có thể lấy lại hai kiện đã nhận. Kế hoạch tiếp theo chỉ chứa phần chưa nhận có căn cứ.
5. Không tự mất hiệu lực. Cần xem thời điểm sự việc được xác minh, chỉ dẫn/thẩm quyền có hiệu lực, phạm vi bằng chứng và quyết định giảm. Giờ máy chủ nhận không thay cho thời điểm bàn giao; nếu đã nhận hợp lệ thì mong muốn rút phải chuyển sang công việc chặn/trả/hoàn tương ứng.
6. Thiếu nộp so giữa khoản thực thu thuộc cùng phạm vi/kỳ với tiền quỹ thực nhận. COD chưa thu vẫn là nghĩa vụ thu có điều kiện theo kết quả hàng, không phải tiền nhân viên đã cầm; cộng vào sẽ tạo thiếu quỹ giả và che khoản chênh thật cần xử lý.

</details>

## Checklist nghiệm thu

- [ ] Yêu cầu thay đổi nêu rõ tổng mới/phần tăng, tập kiện hoặc phần hàng, người có quyền và phiên bản nguồn.
- [ ] Giờ sẵn sàng, khung phục vụ, giờ dự kiến và cuộc hẹn đã chấp thuận được phân biệt; có quy tắc đến hay hoàn tất trước giờ cuối.
- [ ] Tải được tính lại từng chặng bằng khối lượng/thể tích thực phù hợp, không dùng kg quy đổi cước thay tải xe.
- [ ] Phương án kiểm cả các điểm sau, thời lượng phục vụ, hạn kho và kết nối, không chỉ riêng điểm khách vừa sửa.
- [ ] Phương án được chấp thuận đúng phạm vi; chi phí, nhận tách và tác động cam kết được làm rõ khi áp dụng.
- [ ] Phần công việc cũ bị thu hồi có căn cứ và người thực hiện xác nhận; không có hai quyền lấy cạnh tranh trên cùng kiện.
- [ ] Mỗi kiện đã nhận có bằng chứng; phần chưa nhận/rút/chờ xác minh có lý do, người giữ và công việc tiếp theo.
- [ ] Bản tin trùng, phiên bản cũ và dữ liệu ngoại tuyến không tạo thêm lịch, kiện, nhận giữ hoặc làm mất lịch sử đã chấp nhận.
- [ ] Báo cáo theo mốc dữ liệu phân biệt điều đã biết với kết quả hồi cứu, giữ được thời điểm sự việc và chấp nhận.
- [ ] Kết quả lấy, lần giao, POD, thực thu COD và nộp quỹ được đối chiếu riêng; đề nghị giảm không xóa bằng chứng hoặc chênh tiền thật.

## 8. Ghi nhớ khi xử lý thay đổi

Một điều chỉnh tốt phải bảo toàn được ba thứ: **phần hàng phải làm**, **cam kết còn hiệu lực** và **sự việc đã có bằng chứng**. Bắt đầu bằng xác định tổng mới/phần thêm và giờ sẵn sàng theo phạm vi, rồi tính lại toàn tuyến, xin chấp thuận cần thiết và kiểm người thực hiện đã nhận chỉ dẫn.

Sau đó đối chiếu kết quả nhận từng kiện với phần còn mở. Không lấy một lần đến thành công để đóng toàn bộ nhu cầu; không để bản lịch cũ hoặc bản tin đến muộn xóa hàng đã nhận. Kết quả giao và dòng COD tiếp tục có căn cứ riêng, kể cả khi công việc lấy hàng đã khép.

## Tài liệu tham khảo

- [DHL Express Việt Nam — MyDHL+ Create Shipment, Step-by-step Guide](https://mydhl.express.dhl/content/dam/downloads/vn/en/mydhl-guides/create_shipment_step_by_step_guide_vn_en.pdf.coredownload.pdf): tham khảo các dữ liệu ngày lấy, khoảng giờ hàng sẵn sàng, vị trí và khối lượng khi đặt lấy; không dùng làm quy tắc điều phối hoặc ngưỡng tải của tình huống giả định.
- [UPS — Schedule a Pickup, Modify](https://wwwapps.ups.com/apps/pickup/processmodify): tham khảo việc quản lý thay đổi/hủy lịch lấy và liên hệ khi không thể bàn giao theo lịch trong một dịch vụ cụ thể; không suy rằng mọi yêu cầu sửa tự được chấp thuận hoặc mọi mạng có cùng chính sách.
- [GS1 — EPCIS and CBV Linked Data Model: ObjectEvent](https://ref.gs1.org/epcis/ObjectEvent): tra cứu sự kiện gắn với đối tượng, thời điểm sự việc và thời điểm ghi nhận; dùng để tách dữ kiện vận hành khỏi thứ tự tải bản tin, không coi đây là quy tắc nhận giữ hoặc COD riêng của doanh nghiệp.
