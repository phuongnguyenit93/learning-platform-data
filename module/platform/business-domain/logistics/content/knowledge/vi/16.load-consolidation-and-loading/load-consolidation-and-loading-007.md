# Xử lý kiện đến sau giờ chốt hoặc chuyến đã đủ tải

> **Trọng tâm bài học:** Phân tích quyết định giữ chờ, đổi chuyến hoặc mở nhận ngoại lệ khi kiện đến sau giờ chốt hay chuyến không còn tải phù hợp. **Nguyên tắc cốt lõi:** Chỉ chuyển trạng thái theo bằng chứng vật lý và quyền phê duyệt tương ứng; còn tải số học, có giữ chỗ hoặc được duyệt chưa chứng minh kiện đã xếp và bàn giao.

## Mục tiêu học tập

- Phân biệt kiện đến sau chốt, kiện thiếu tải phù hợp và kiện chỉ đồng bộ bằng chứng muộn.
- Tính tải cam kết, tải khả dụng theo từng chỉ tiêu và phát hiện trường hợp còn kg nhưng hết vị trí.
- Thiết kế quy tắc giữ chờ, giữ chỗ, đổi chuyến và mở lại bảng kê với người chịu trách nhiệm cụ thể.
- Kiểm chứng trạng thái qua nhật ký quét, vị trí kho và bảng kê bàn giao khi có quét trùng, sai thứ tự hoặc mất kết nối.
- Viết tiêu chí nghiệm thu bảo toàn từng kiện, điều kiện giao một phần và nghĩa vụ COD khi các kiện đi khác chuyến.

Trong khâu gom chuyến và xếp tải, một kiện đã đến kho chưa chắc đã được lên chuyến dự kiến. Kiện có thể đến sau giờ chốt nhận xếp, đến trước giờ chốt nhưng không còn chỗ phù hợp, hoặc có dữ liệu nhận trước trong khi hàng vẫn chưa có mặt. Nếu chỉ chuyển trạng thái sang “chuyến sau”, doanh nghiệp dễ mất dấu vị trí kiện, đếm sai tải xe và bỏ sót cam kết giao hàng.

Bài học này tập trung vào cách phân tích nghiệp vụ cho hai ngoại lệ trên: xác định dữ kiện đáng tin, chọn phương án vận hành, kiểm soát quyền đổi chuyến và nghiệm thu bằng nhật ký quét mã, bằng chứng bàn giao. Các mốc giờ, mã kiện và ngưỡng tải trong ví dụ là giả định học tập, không phải quy định áp dụng cho mọi mạng lưới.

## 1. Phân biệt đúng đối tượng trước khi xử lý ngoại lệ

| Đối tượng | Ý nghĩa trong bài toán | Sai lầm cần tránh |
|---|---|---|
| Đơn hàng | Yêu cầu thương mại của khách, có thể chứa nhiều sản phẩm và được đóng thành nhiều kiện | Đổi chuyến một kiện rồi đổi trạng thái toàn bộ đơn thành “đã đi” |
| Kiện hàng | Đơn vị vật lý được nhận, lưu tại vị trí kho, xếp lên hoặc dỡ khỏi phương tiện | Dùng số đơn thay cho mã kiện để tính tải |
| Vận đơn | Hồ sơ vận chuyển liên kết hàng hóa, nơi nhận, dịch vụ và các điều kiện liên quan; quan hệ với kiện theo mô hình của doanh nghiệp | Mặc định một vận đơn luôn bằng một kiện |
| Chuyến và chặng | Chuyến là một lượt vận hành phương tiện; chặng là phần di chuyển giữa các điểm trong hành trình | Đổi chặng trung chuyển rồi làm mất lịch sử chặng trước |
| Lần giao | Một lần tổ chức giao cho người nhận, có kết quả và bằng chứng riêng | Tính việc lỡ chuyến trung chuyển thành một lần giao thất bại |
| Bản ghi phân bổ tải | Ý định giữ chỗ cho kiện trên một chuyến, chưa phải bằng chứng đã xếp | Có tên trên bảng kê dự kiến là coi như hàng đã lên xe |

Ví dụ, đơn DH-84 có ba kiện K-841, K-842, K-843 liên kết với vận đơn VD-84. Hai kiện đã xếp lên chuyến, kiện thứ ba đến sau giờ chốt. Cần biết từng kiện đang ở đâu, ai giữ và dự kiến đi chuyến nào. Chưa có cơ sở để ghi nhận đơn đã giao một phần cho người nhận: đây mới là tách dòng hàng ở chặng trung chuyển, không phải kết quả giao cuối.

## 2. “Đến muộn” và “đủ tải” là hai điều kiện khác nhau

### 2.1. Chốt nhận xếp không đồng nghĩa với giờ xe rời kho

Một chuyến có thể có nhiều mốc:

- **Chốt kế hoạch:** ngừng gom tự động để bộ phận điều phối ổn định dự kiến tải.
- **Chốt nhận xếp:** mốc cuối kiện đủ điều kiện được nhận vào luồng xếp thông thường.
- **Chốt bảng kê và bàn giao:** xác nhận danh sách thực xếp, trách nhiệm và các sai lệch còn mở.
- **Rời kho:** phương tiện thực sự được phép xuất phát và đã rời điểm bàn giao theo bằng chứng vận hành.

Khoảng giữa chốt nhận xếp và rời kho dành cho hoàn tất xếp, kiểm đếm, đối soát và bàn giao. Không được coi toàn bộ khoảng này là thời gian đệm có thể tự do nhận thêm hàng.

BA cần chốt rõ trong quy tắc nghiệp vụ:

1. Sự kiện nào được xem là “đến”: phương tiện vào cổng, dỡ khỏi xe đến, nhận tại khu gom hay quét nhận kiện tại đúng khu vực?
2. Mốc áp dụng theo điểm kho, chuyến, tuyến hay loại dịch vụ nào?
3. Quy tắc biên là `thời_điểm_đủ_điều_kiện <= giờ_chốt` hay `< giờ_chốt`?
4. Nếu đổi giờ chốt, ai được đổi, hiệu lực từ lúc nào và các kiện đang chờ được xử lý ra sao?
5. Khi thiếu chứng cứ thời điểm hoặc đồng hồ thiết bị sai, ai xác minh và có cho phép ngoại lệ không?

Trong bài này, “đến trước chốt” nghĩa là đã có mặt tại khu nhận xếp được quy định, có bằng chứng nhận hợp lệ và hoàn tất các điều kiện cần cho việc nhận xếp. Chỉ tạo nhãn hoặc gửi trước danh sách điện tử chưa thỏa điều kiện đó.

### 2.2. Đủ tải không chỉ là hết số kilôgam

Khả năng nhận thêm một kiện phải thỏa đồng thời các giới hạn được vận hành phê duyệt, chẳng hạn:

- Khối lượng hàng cho phép của phương tiện trên chuyến, đã tính các phần tải không dành cho lô hàng đang phân bổ.
- Thể tích sử dụng được, không phải toàn bộ thể tích hình học thùng xe.
- Vị trí pallet, lồng, bao hoặc ô xếp nếu mạng lưới quản lý tải theo các đơn vị này.
- Kích thước cửa và khoang, khả năng chồng xếp, thứ tự dỡ tại các điểm dừng.
- Điều kiện bảo quản, tương thích hàng và giới hạn sắp xếp đã được xác nhận.
- Thời gian còn lại để xếp, kiểm đếm và bàn giao trước khi xuất phát.

Các chỉ tiêu kg, m³ và vị trí không được cộng trực tiếp với nhau. Một xe còn nhiều kg nhưng hết vị trí xếp vẫn có thể không nhận thêm kiện. Mặt khác, thỏa các phép trừ số học chỉ là điều kiện cần; kiện còn phải xếp được thực tế và không vi phạm các ràng buộc khác.

Nếu hàng nằm trong bao hoặc lồng, cần thống nhất cách tính khối lượng, thể tích và số đơn vị tải. Không tính đồng thời toàn bộ tải của vật chứa và tải các kiện con như hai lô độc lập. Khi đổi bao hoặc mở lồng, quan hệ chứa hàng và tải hiệu dụng phải được xác nhận lại.

### 2.3. Bốn tổ hợp cần phân biệt

| Thời điểm đủ điều kiện | Khả năng nhận thêm | Hướng xử lý mặc định |
|---|---|---|
| Trước hoặc đúng chốt theo quy tắc | Còn tải phù hợp | Xét phân bổ, sau đó xếp và bàn giao theo quy trình |
| Trước chốt | Không còn tải phù hợp | Giữ có kiểm soát, tìm chuyến thay thế hoặc xem xét điều chỉnh tải |
| Sau chốt | Còn tải phù hợp | Không tự động xếp; xét cửa ngoại lệ nếu còn được phép mở nhận |
| Sau chốt | Không còn tải phù hợp | Chuyển phương án thay thế; không dùng ưu tiên dịch vụ để bỏ qua giới hạn tải |

Ngoài bốn tổ hợp này, kiện chưa đủ thông tin đo, sai nhãn, hư hỏng hoặc đang chờ xác minh phải đi luồng kiểm tra riêng. Không gán tất cả vào lý do “hết tải” để làm đẹp báo cáo.

## 3. Hồ sơ ngoại lệ phải trả lời được những câu hỏi nào?

Một hồ sơ xử lý kiện lỡ chuyến nên kết nối được các nhóm thông tin sau:

| Nhóm | Dữ liệu cần giữ | Mục đích vận hành |
|---|---|---|
| Nhận dạng | Mã kiện, liên kết đơn và vận đơn, mã vật chứa nếu có | Không nhầm một kiện với toàn bộ đơn |
| Hiện trạng vật lý | Kho, khu/ô chờ, người hoặc tổ giữ, tình trạng kiện | Tìm được hàng trong thời gian chờ |
| Thời điểm | Giờ sự kiện tại hiện trường, giờ hệ thống nhận, múi giờ/độ lệch và nguồn ghi | Giải thích kiện thực sự đến muộn hay chỉ đồng bộ muộn |
| Chuyến liên quan | Chuyến dự kiến cũ, chặng, phiên bản giờ chốt, trạng thái bàn giao | Biết quyết định đang dựa trên kế hoạch nào |
| Nhu cầu tải | Khối lượng, thể tích, đơn vị tải, nguồn đo và thời điểm đo | Kiểm tra kiện có thực sự vừa chuyến thay thế |
| Cam kết | Hạn dịch vụ, mốc nối chuyến, điều kiện được tách kiện | Đánh giá tác động thay vì chỉ tìm xe còn chỗ |
| Quyết định | Lý do không nhận, phương án đã xét, người quyết định, thời hạn xử lý tiếp | Tránh kiện nằm chờ vô chủ |
| Bằng chứng | Lần quét, biên bản dỡ/xếp, bảng kê được xác nhận, lịch sử đổi chuyến | Đối chiếu tải và trách nhiệm sau này |

Nên tách **lý do** khỏi **phương án**. “Đến sau chốt” là lý do; “chờ chuyến T-219” là phương án. Một kiện có thể đồng thời đến muộn và không còn vị trí xếp, nhưng vẫn cần lý do chính cùng các điều kiện kèm theo để phân tích nguyên nhân.

Các nhãn như “ưu tiên”, “gấp”, “khách quan trọng” chỉ có giá trị khi gắn với quy tắc dịch vụ và quyền phê duyệt cụ thể. Một ghi chú tự do không được tự cấp quyền mở lại chuyến hoặc đẩy kiện khác khỏi tải đã xác nhận.

## 4. Luồng quyết định từ phát hiện đến nhận lại vào chuyến

```mermaid
flowchart TD
    A[Kiện đến khu gom hoặc bị từ chối xếp] --> B[Đối chiếu mã kiện và tình trạng thực tế]
    B --> C{Đủ dữ kiện và điều kiện nhận xếp?}
    C -- Không --> D[Giữ kiểm tra tại vị trí xác định]
    C -- Có --> E[Đối chiếu giờ chốt và tải khả dụng]
    E --> F{Trong cửa nhận và còn tải phù hợp?}
    F -- Có --> G[Giữ chỗ có hiệu lực trên chuyến]
    F -- Không --> H[Mở ngoại lệ và đánh giá phương án]
    H --> I{Ngoại lệ được duyệt và có thể thực hiện?}
    I -- Có --> G
    I -- Không --> J[Giữ chờ có chủ sở hữu và chuyến dự kiến tiếp]
    J --> K[Đến hạn kiểm tra lại hoặc có chuyến phù hợp]
    K --> E
    G --> L[Quét xếp và đối chiếu tải thực]
    L --> M[Chốt bảng kê và bàn giao]
```

### Bước 1: Ghi nhận nhận hàng, không gán nhầm đã xếp

Quét nhận kiện tại kho vẫn phải được ghi nhận ngay cả khi kiện không được lên chuyến cũ. Việc lỡ chuyến không phải lý do từ chối lưu bằng chứng đang giữ hàng. Tại bước này, trạng thái vật lý có thể là “đã nhận tại khu gom”, còn trạng thái phân bổ là “chưa có chuyến khả thi”.

Nếu hàng mới ở cổng và chưa bàn giao cho kho, phải mô tả đúng trách nhiệm hiện tại. Không dùng một lần quét thông báo của đơn vị đến làm bằng chứng kho đã nhận đủ hàng.

### Bước 2: Chụp lại cơ sở quyết định

Tại thời điểm xét nhận xếp, cần lưu giờ chốt đang có hiệu lực, tải đã cam kết, tải đang giữ chỗ và các giới hạn liên quan. Khi hai nhân viên xử lý đồng thời, cả hai không thể cùng dùng một chỗ trống cuối cùng.

Về nghiệp vụ, một yêu cầu giữ chỗ chỉ thành công khi vẫn còn đủ tải tại lúc xác nhận. Yêu cầu không thành công phải nhận kết quả rõ ràng để chọn phương án khác; không được báo “đã phân bổ” rồi âm thầm mất chỗ.

### Bước 3: Đánh giá tác động dịch vụ

Không dừng ở câu hỏi “chuyến sau còn chỗ không”. Cần xem chuyến thay thế có đến kịp mốc nối chặng, giờ xử lý tại điểm nhận và khung giao đã cam kết hay không. Chuyến xuất phát sớm hơn nhưng bỏ lỡ điểm nối hoặc phải vòng xa có thể không bảo vệ cam kết tốt hơn.

Dự kiến không đủ dữ kiện phải được thể hiện là “chưa xác nhận”. Không thay lịch dự kiến nội bộ bằng một thời gian giao chắc chắn cho khách.

### Bước 4: Chọn phương án trong quyền hạn

| Phương án | Điều kiện cần kiểm tra | Kiểm soát không được bỏ qua |
|---|---|---|
| Đưa vào chuyến tiếp theo | Lịch chạy, tải phù hợp, hạn dịch vụ, khả năng lưu chờ | Có vị trí kho, người theo dõi, thời điểm xét lại |
| Đi chuyến khác cùng hướng | Điểm dừng nhận được kiện, chặng tiếp theo tương thích | Không tự sửa địa chỉ nhận hay điều kiện dịch vụ |
| Mở nhận ngoại lệ trên chuyến cũ | Chưa rời kho, còn được phép mở, còn tải, đủ thời gian thao tác | Duyệt mở lại, sửa bảng kê và bàn giao lại nếu cần |
| Chuyển sang phương tiện khác | Phương tiện phù hợp, năng lực nhận tại các điểm, chi phí được chấp thuận | Xác nhận bàn giao hàng thực và kế hoạch chặng sau |
| Điều chỉnh cơ cấu tải | Quy tắc ưu tiên cho phép, kiện bị dời vẫn kiểm soát được | Ghi nhận dỡ, hoàn trả vị trí kho và tái phân bổ kiện bị dời |
| Tách các kiện của một đơn/vận đơn | Điều kiện dịch vụ, cam kết và thỏa thuận hiện hành cho phép | Theo dõi từng kiện; không tự chia một kiện vật lý hoặc số tiền COD |

Ưu tiên bảo vệ hạn dịch vụ phải được thực hiện bên trong các giới hạn an toàn và khả thi. Nếu không có phương án nào đáp ứng, kết quả đúng là ghi nhận rủi ro trễ và chuyển cấp quyết định, không phải làm đẹp trạng thái.

### Bước 5: Đóng ngoại lệ bằng bằng chứng thực hiện

Phê duyệt là cho phép thực hiện, chưa phải đã thực hiện. Hồ sơ chỉ chuyển sang “đã xử lý bằng đổi chuyến” khi các hành động tương ứng đã được xác nhận: giải phóng phân bổ cũ, nhận phân bổ mới, cập nhật vị trí thực và bàn giao đúng thời điểm.

Nếu không lên được chuyến thay thế, phải giữ ngoại lệ mở hoặc tạo lần xử lý tiếp liên kết. Không đóng ngoại lệ vì nhân viên đã chọn một mã chuyến trong danh sách.

## 5. Quản lý trạng thái: tách vật lý, phân bổ và ngoại lệ

Không nên ép tất cả vào một trạng thái duy nhất “chờ vận chuyển”. Ba chiều thông tin cần độc lập nhưng được kiểm tra chéo:

| Chiều | Ví dụ giá trị | Điều kiện thay đổi |
|---|---|---|
| Vật lý và trách nhiệm | Tại ô chờ, đang chuyển ra cửa xếp, đã xếp, đã bàn giao, đã rời kho | Bằng chứng thao tác hoặc bàn giao hợp lệ |
| Phân bổ | Chưa phân bổ, giữ chỗ, xác nhận chuyến, hủy phân bổ cũ | Quyết định tải và hiệu lực giữ chỗ |
| Ngoại lệ | Đến sau chốt, thiếu tải phù hợp, chờ duyệt, chờ xác minh, đã giải quyết | Điều kiện ngoại lệ và kết quả xử lý |

Một kiện không được có hai phân bổ tải có hiệu lực cho cùng một chặng nếu mô hình vận hành không cho phép. Trong lúc đổi chuyến, cần có trạng thái chuyển đổi rõ ràng: đang chờ nhận chỗ ở chuyến mới không đồng nghĩa chỗ mới đã bảo đảm.

### Tải giữ chỗ và tải thực xếp

Với từng chỉ tiêu, có thể mô tả:

```text
Tải cam kết = tải đã xếp + tải giữ chỗ còn hiệu lực nhưng chưa xếp
Tải khả dụng = giới hạn cho phép của chuyến - tải cam kết
```

Hai tập “đã xếp” và “giữ chỗ chưa xếp” không được chồng lặp. Khi kiện chuyển từ giữ chỗ sang đã xếp, tổng cam kết không tăng thêm một lần nữa. Nếu kiện đã xếp mà bị chuyển chuyến, tải thực chỉ được giải phóng khi có bằng chứng dỡ và đối chiếu phù hợp, không chỉ vì hủy phân bổ trên màn hình.

Giữ chỗ phải có thời hạn hoặc điều kiện rà soát. Khi hết hiệu lực, cần thông báo cho vị trí vận hành liên quan và ngăn xếp theo quyền cũ. Không được tự giải phóng một kiện thực tế đã xếp chỉ vì đồng bộ sự kiện đến chậm.

### Chuyến đã chốt hoặc đã rời kho

- **Đã chốt nhưng chưa rời:** chỉ mở lại theo quyền đã quy định. Nếu bảng kê hoặc bàn giao thay đổi, phiên bản mới phải được xác nhận bởi các bên chịu trách nhiệm tương ứng.
- **Đã rời kho:** không cho thêm kiện đang ở kho vào lịch sử thực xếp của chuyến. Nếu có chứng cứ kiện đã lên từ trước nhưng thiếu ghi nhận, xử lý như bổ sung bằng chứng và đối soát sai lệch, không như một lần xếp mới sau khi xe đi.
- **Chưa rõ đã rời hay chưa:** cần xác minh trước khi mở nhận ngoại lệ; trạng thái kết nối chậm không phải bằng chứng xe vẫn ở cửa xếp.

## 6. Quét trùng, sai thứ tự và mất kết nối

### 6.1. Quét trùng không làm phát sinh thêm tải

Một kiện bị quét xếp hai lần trên cùng chuyến phải được nhận biết là cùng một đơn vị vật lý. Nhật ký có thể giữ cả hai thao tác để điều tra, nhưng tải và số kiện chỉ tăng một lần nếu lần sau không đại diện cho hành động mới.

Cần phân biệt:

- Gửi lại cùng một sự kiện do mạng chập chờn.
- Hai lần quét khác nhau nhưng cùng mô tả một lần xếp.
- Quét lại sau khi đã dỡ rồi xếp lại, là chuỗi hành động thực mới.
- Hai vật thể mang cùng mã nhãn, là lỗi định danh cần giữ kiểm tra, không được mặc định là quét trùng vô hại.

### 6.2. Sự kiện đến sai thứ tự không được kéo lùi hiện trạng tùy tiện

Ví dụ hệ thống nhận sự kiện “dỡ khỏi chuyến cũ” sau sự kiện “nhận tại ô chờ”. Không được chỉ dựa vào thứ tự hệ thống nhận để kết luận kiện đang trên chuyến cũ hoặc để trừ tải lần thứ hai. Cần đối chiếu thời gian hiện trường, liên kết thao tác, người thực hiện và bằng chứng vật lý.

Một sự kiện đến muộn mâu thuẫn với chuỗi bàn giao đã xác nhận phải đi hàng đợi đối soát. Mọi điều chỉnh cần giữ dấu vết trước/sau, lý do và người chấp thuận. Không xóa sự kiện sai để tạo ra một lịch sử trông liền mạch.

### 6.3. Mất kết nối không tự cấp ngoại lệ sau chốt

Giả sử thiết bị ghi nhận kiện tại khu gom lúc 14:29, giờ chốt là 14:30 nhưng đến 14:36 mới đồng bộ. Cần xác minh dấu giờ, thiết bị, vị trí và bằng chứng nhận; nếu đủ tin cậy có thể kết luận kiện đến trước chốt theo quy tắc đã định. Kết luận đó không đồng nghĩa kiện có chỗ, đã lên xe hay được phép mở lại chuyến.

Nếu kho được phép xếp khi ngoại tuyến, quy trình phải xác định trước:

1. Ai cấp quyền xếp và hạn mức tải có thể dùng khi chưa thấy dữ liệu mới nhất?
2. Danh sách hoặc bằng chứng cục bộ nào làm cơ sở kiểm đếm?
3. Làm sao tránh hai tổ cùng sử dụng một phần tải còn lại?
4. Trước khi xuất phát, ai đối soát tải thực với bảng kê và xử lý chênh lệch?
5. Nếu không xác minh được dữ kiện, chuyến hoặc kiện nào phải chờ quyết định?

Không lấy thời gian người dùng nhập lại làm giờ sự kiện gốc. Nếu đồng hồ không tin cậy, hồ sơ phải thể hiện mức chưa chắc chắn thay vì sửa lùi thời gian để vượt qua điều kiện chốt.

## 7. Xử lý đơn nhiều kiện và tiền thu hộ

Khi một đơn có nhiều kiện, việc tách chuyến làm phát sinh hai câu hỏi riêng:

- **Vận chuyển:** có cho phép các kiện đi khác chuyến hoặc khác ngày không? Điểm đến có thể giữ và gom đủ trước giao không?
- **Giao nhận và COD:** có cho giao một phần không, thu tiền tại lần giao nào, và phân bổ tiền theo căn cứ nào?

Không suy ra câu trả lời thứ hai từ câu trả lời thứ nhất. Hai kiện đi hai chuyến vẫn có thể được gom đủ ở kho đích và giao cùng một lần. Ngược lại, nếu khách đã có thỏa thuận giao một phần, mỗi lần giao cần ghi số kiện giao thực, bằng chứng giao hàng và khoản COD được phép thu cho lần đó.

Ví dụ VD-84 có ba kiện, tổng COD 1.200.000 đồng. Dời một kiện sang chuyến sau không có nghĩa mỗi kiện mặc định mang 400.000 đồng COD. Nếu chưa có quy tắc phân bổ được duyệt, phải giữ nguyên nghĩa vụ thu theo hồ sơ hợp lệ và chuyển xử lý điều kiện giao; không tự chia tiền để thuận lợi cho điều phối.

Bảng kê trung chuyển chứng minh kiện và trách nhiệm bàn giao, không chứng minh đã thu COD từ người nhận. Khi đến khâu giao, phải đối chiếu bằng chứng giao hàng, ghi nhận thu thực tế và bảng kê COD theo từng lần giao hợp lệ. Nếu thu lệch, mở ngoại lệ tiền riêng liên kết với các kiện liên quan; không sửa dữ liệu xếp chuyến để che chênh lệch.

## 8. Sản phẩm mẫu: xử lý kiện vừa tải tổng nhưng hết vị trí

### 8.1. Dữ kiện

Kho A xử lý chuyến T-218 đi kho B, giả định:

- Chốt nhận xếp lúc 14:30, dự kiến rời kho 15:00; nhận đủ điều kiện đúng 14:30 được tính trong chốt.
- Giới hạn hàng của chuyến: 1.000 kg, 6,00 m³, 30 vị trí tải.
- Tải cam kết hợp lệ hiện tại: 925 kg, 5,55 m³, 28 vị trí; chưa có ngoại lệ đo đạc hoặc xếp thực tế.
- Các kiện dưới đây đã kiểm tra điều kiện hàng thông thường; mỗi kiện chiếm riêng một vị trí, không được ghép chung trong ví dụ.

| Kiện | Giờ đủ điều kiện tại khu gom | Khối lượng | Thể tích | Vị trí cần |
|---|---|---:|---:|---:|
| K-A | 14:24 | 25 kg | 0,15 m³ | 1 |
| K-B | 14:26 | 40 kg | 0,20 m³ | 1 |
| K-C | 14:28 | 5 kg | 0,05 m³ | 1 |
| K-D | 14:34 | 8 kg | 0,04 m³ | 1 |

Các yêu cầu được xác nhận lần lượt K-A rồi K-B. Tải sau hai lần phân bổ là:

```text
Khối lượng: 925 + 25 + 40 = 990 kg
Thể tích:   5,55 + 0,15 + 0,20 = 5,90 m³
Vị trí:     28 + 1 + 1 = 30
Còn lại:    10 kg; 0,10 m³; 0 vị trí
```

### 8.2. Quyết định cho từng kiện

- **K-A, K-B:** trước chốt và đủ tải khi xác nhận, được giữ chỗ. Chỉ sau quét xếp hợp lệ mới ghi “đã xếp”.
- **K-C:** trước chốt, vừa khối lượng và thể tích còn lại nhưng không còn vị trí. Lý do chính là thiếu vị trí tải, không phải đến muộn. Kiện được đưa vào ô chờ xác định và tìm chuyến phù hợp.
- **K-D:** đến sau chốt; đồng thời chuyến hiện hết vị trí. Dù K-D chỉ nặng 8 kg, không thể được nhận tự động chỉ vì còn 10 kg.

Điều phối nhận thông tin T-219 có đủ năng lực và đến kho B trước mốc xử lý cần thiết. K-C được chuyển sang dự kiến T-219, rồi xác nhận giữ chỗ khi bộ phận phụ trách chuyến mới chấp nhận. K-D được đánh giá riêng theo hạn dịch vụ; không được mặc định đi cùng chỉ vì cũng đang chờ.

Nếu chưa có chỗ xác nhận ở T-219, trạng thái đúng của K-C là “chờ phương án” hoặc “chờ xác nhận T-219”, không phải “đã đổi chuyến thành công”.

### 8.3. Nếu muốn thay K-B bằng K-C

Dời K-B ra sẽ giải phóng một vị trí, nhưng cần biết K-B chỉ giữ chỗ hay đã xếp. Nếu đã xếp, phải xác nhận dỡ, chuyển về ô chờ và cập nhật bàn giao tương ứng trước khi vị trí đó được dùng cho K-C. Đồng thời phải kiểm tra quyền ưu tiên, tác động đến cam kết của K-B và phương án tiếp theo cho K-B.

Nếu thao tác làm vượt giờ chốt, còn cần duyệt mở nhận ngoại lệ. Có chỗ trống sau điều chỉnh không làm mất yêu cầu này. Nếu chuyến đã rời kho, phương án thay kiện trên chuyến đó không còn hợp lệ.

### 8.4. Sản phẩm đầu ra hoàn chỉnh của ca xử lý

Nhánh dưới đây hoàn tất phương án giữ K-A, K-B trên T-218, chuyển K-C và K-D sang T-219; **không thực hiện nhánh thay K-B ở mục 8.3**. Bổ sung giả định học tập: T-219 chốt nhận xếp 16:00, rời kho 16:20, còn 100 kg, 1,00 m³ và 5 vị trí trước khi xét hai kiện. Điều phối đã kiểm tra riêng từng kiện và xác nhận T-219 vẫn đáp ứng mốc xử lý ở kho B cho cả K-C lẫn K-D; các số đo và điều kiện xếp không thay đổi.

**Bảng quyết định và thực hiện cuối ca:**

| Kiện | Kết quả xét T-218 | Phương án được xác nhận | Vị trí, trách nhiệm và bằng chứng kết thúc |
|---|---|---|---|
| K-A | Giữ chỗ trước chốt, còn tải khi xác nhận | Giữ T-218 | Quét xếp 14:36; có trong bảng kê T-218 chốt 14:50, bên nhận chuyến xác nhận bàn giao 14:55 |
| K-B | Giữ chỗ trước chốt, còn tải khi xác nhận | Giữ T-218 | Quét xếp 14:38; cùng bảng kê và lần bàn giao đã xác nhận của T-218 |
| K-C | Từ chối giữ chỗ vì hết vị trí, không gán đến muộn | Tổ kho giữ tại ô C-01; T-219 xác nhận chỗ 15:10 | Quét xếp T-219 lúc 15:35; bảng kê chốt 16:05, bên nhận chuyến xác nhận bàn giao 16:10 |
| K-D | Từ chối nhận thường vì sau chốt và hết vị trí | Tổ kho giữ tại ô C-02; đánh giá dịch vụ riêng, T-219 xác nhận chỗ 15:12 | Quét xếp T-219 lúc 15:36; có trong bảng kê và lần bàn giao đã xác nhận của T-219 |

Tổ kho giữ trách nhiệm đối với K-C/K-D trong thời gian chờ, có hạn rà soát 15:15 nếu chưa xác nhận được chỗ. Sau quét xếp, hồ sơ ghi cửa xếp/chuyến thực tế; trách nhiệm chuyển theo xác nhận bàn giao, không chỉ theo lựa chọn mã chuyến. Nhật ký rời kho xác nhận T-218 lúc 15:00 và T-219 lúc 16:20. Hồ sơ ngoại lệ của K-C/K-D đóng theo kết quả đã bàn giao đúng chuyến mới, giữ nguyên lý do ban đầu và toàn bộ lịch sử.

Đối soát cuối ca:

- T-218 vẫn cam kết 990 kg, 5,90 m³, 30 vị trí. K-A/K-B từ giữ chỗ sang tải thực không làm tăng tổng lần hai; 925 kg, 5,55 m³, 28 vị trí nền được giả định đã đối soát đủ trước chốt bảng kê.
- T-219 nhận thêm 13 kg, 0,09 m³, 2 vị trí; phần khả dụng còn 87 kg, 0,91 m³, 3 vị trí. Mỗi kiện chỉ có một phân bổ có hiệu lực cho chặng này; hai lần xét ở hai chuyến không tạo hai tải thực.
- Không có kết quả giao cho người nhận hoặc thu COD nào được tạo từ ca gom chuyến. Bảng kê trung chuyển chỉ xác nhận hàng thực và bàn giao trách nhiệm.

**Bộ tiêu chí nghiệm thu dùng lại cho ca:**

| Mã | Given — điều kiện có sẵn | When — thao tác/sự kiện | Then — kết quả kiểm chứng được |
|---|---|---|---|
| AC-01 | T-218 còn 0 vị trí sau K-A/K-B, K-C đến 14:28 | Xét giữ chỗ K-C | Từ chối với lý do thiếu vị trí; ghi C-01, tổ kho giữ, hạn rà soát; tải T-218 không đổi |
| AC-02 | K-D đến 14:34, T-218 chốt 14:30 và hết vị trí | Xét K-D | Lưu cả hai điều kiện; không tự mở T-218; xét cam kết của K-D trước khi xác nhận T-219 |
| AC-03 | K-C có chỗ T-219 nhưng chưa quét xếp | Nhân viên xác nhận phân bổ | Chỉ ghi giữ chỗ; không ghi đã xếp/đã bàn giao và không đóng ca như đã thực hiện xong |
| AC-04 | K-C đã xếp T-219 lúc 15:35, chưa dỡ | Thiết bị gửi lại cùng sự kiện xếp | Giữ nguyên tải, số kiện và trách nhiệm; giữ dấu vết gửi lại để đối soát |
| AC-05 | Bảng kê T-219 khớp tải thực của K-C/K-D | Bên nhận chuyến xác nhận bàn giao 16:10 | Chuyển trách nhiệm theo quy tắc đã thống nhất, đóng ngoại lệ với liên kết bằng chứng; không tạo lần giao hoặc khoản thu COD |

### 8.5. Vì sao chọn thiết kế này?

1. **Tách lý do và phương án:** K-C thiếu vị trí, K-D vừa muộn vừa thiếu vị trí; cùng đi T-219 không làm hai nguyên nhân trở thành một. Báo cáo vì thế chỉ đúng nơi cần cải thiện.
2. **Tách giữ chỗ, xếp và bàn giao:** Cần ba bằng chứng khác nhau để không coi kế hoạch thành hiện thực hoặc chuyển trách nhiệm quá sớm. Đây cũng là cơ sở không cộng trùng tải khi quét xếp.
3. **Đánh giá từng cam kết dịch vụ:** T-219 chỉ được xác nhận sau khi kiểm tra riêng K-C và K-D. Một kiện được chuyển thành công không tự cấp quyết định cho kiện khác đang ở ô chờ.
4. **Giữ vết ngoại lệ và phương án thất bại:** Nếu T-219 từ chối chỗ hoặc chuyến đã rời trước lúc xếp, K-C/K-D vẫn ở kho với tổ giữ và hạn rà soát; không đóng ngoại lệ. Nếu muốn quay lại T-218, phải thỏa quyền mở lại và tải thực, không dựa vào chỗ dự kiến đã hết hiệu lực.

## 9. Quyền hạn và điểm bàn giao trách nhiệm

Phân tích cần ghi rõ quyền theo vai trò, không chỉ ghi chung “nhân viên xử lý”:

| Vai trò | Trách nhiệm chính | Giới hạn cần làm rõ |
|---|---|---|
| Nhân viên nhận/gom | Xác nhận có hàng, vị trí, tình trạng và số đo theo quy trình | Không tự duyệt mở chuyến đã chốt |
| Tổ xếp dỡ | Xác nhận hàng xếp/dỡ thực tế và sai lệch so với dự kiến | Không đổi nghĩa vụ COD hay cam kết dịch vụ |
| Điều phối | Chọn chuyến, xét tác động nối chuyến và đề xuất ưu tiên | Không tự vượt tải hoặc bỏ bằng chứng bàn giao |
| Người duyệt ngoại lệ | Duyệt trong phạm vi chuyến, chi phí và điều kiện được giao | Không biến một phương án bất khả thi thành hợp lệ |
| Người nhận bàn giao chuyến | Xác nhận nhận trách nhiệm theo danh sách thực | Cần xác nhận lại khi thay đổi danh sách sau bàn giao |
| Bộ phận theo dõi dịch vụ | Theo dõi rủi ro trễ, cập nhật thông tin theo quyền và quy trình | Không hứa thời gian chưa được xác nhận |

Quyền giữ hàng tại kho chuyển sang người nhận chuyến tại mốc nào phải theo thỏa thuận vận hành. Quét xếp đơn lẻ không nhất thiết đã chuyển toàn bộ trách nhiệm. Một kiện đang chờ cần có người phụ trách và thời hạn kiểm tra lại ngay cả khi chưa tìm được chuyến.

## 10. Tiêu chí nghiệm thu theo bằng chứng vận hành

Các tình huống sau mô tả kết quả quan sát được, không yêu cầu người học xây dựng thuật toán hay thiết kế hệ thống ngoài phạm vi vận hành.

| Tình huống kiểm tra | Kết quả cần có |
|---|---|
| Kiện nhận đúng 14:30 với quy tắc bao gồm mốc chốt | Không bị gán đến muộn; vẫn phải kiểm tra tải và điều kiện xếp |
| Có dữ liệu vận đơn trước chốt nhưng hàng đến khu gom sau chốt | Không dùng thời gian tạo vận đơn để coi kiện đã đến trước chốt |
| Còn kg và m³ nhưng hết vị trí | Không xác nhận giữ chỗ; hiển thị đúng ràng buộc vị trí và lưu ô chờ |
| Hai yêu cầu cùng lấy vị trí cuối | Chỉ một yêu cầu giữ chỗ thành công; yêu cầu còn lại có kết quả từ chối và hướng xử lý tiếp |
| Quét xếp trùng cùng một kiện | Số kiện, tải cam kết và tải thực không tăng lặp; nhật ký vẫn đủ đối chiếu |
| Quét “đã xếp” nhưng chưa có giữ chỗ hợp lệ | Không âm thầm bỏ qua; xác minh hiện trạng và quyền xếp, đối soát tải trước khi chốt chuyến |
| Hủy phân bổ kiện đã xếp nhưng chưa có bằng chứng dỡ | Không giải phóng tải thực như thể hàng đã ở kho |
| Sự kiện trước chốt đồng bộ sau chốt | Tách giờ hiện trường với giờ tiếp nhận, xác minh bằng chứng; không tự xếp hoặc tự mở chuyến |
| Sự kiện cũ đến sau khi đã xác nhận bàn giao | Không tự kéo lùi trạng thái; phát hiện mâu thuẫn và chuyển đối soát có dấu vết |
| Đổi chuyến mới thất bại giữa chừng | Không để hai phân bổ hiệu lực hoặc không còn ai giữ kiện; thể hiện rõ chỗ cũ, chỗ mới và bước cần xử lý |
| Mở lại bảng kê đã bàn giao | Có quyền duyệt, phiên bản thay đổi và xác nhận lại của bên chịu trách nhiệm liên quan |
| Chuyến đã rời kho, kiện vẫn ở ô chờ | Không được ghi thêm như một kiện mới đã xếp trên chuyến đó |
| Hai trong ba kiện đi trước | Truy vết đủ từng kiện và quan hệ vận đơn; không phát sinh lần giao hay thu COD từ việc tách chuyến |
| Đo lại làm tăng nhu cầu tải vượt phần còn lại | Dừng xác nhận mới, đánh giá lại phương án và lưu số đo cũ/mới; không ép số đo xuống để vừa chuyến |
| Không còn phương án bảo vệ hạn dịch vụ | Ghi nhận rủi ro, người xử lý tiếp và thông tin dự kiến đúng mức chắc chắn; không giả lập đã xuất kho |

Để nghiệm thu một ca, cần đối chiếu ít nhất: nhật ký quét, lịch sử phân bổ tải, vị trí tồn tại kho và bảng kê thực bàn giao. Trạng thái trên một màn hình riêng lẻ không đủ chứng minh toàn bộ chuỗi đúng.

## 11. Theo dõi hiệu quả và tìm đúng nguyên nhân

Một số chỉ số hữu ích cho vận hành:

- Số kiện không lên chuyến dự kiến, tách theo lý do đến muộn, thiếu khối lượng, thể tích, vị trí, điều kiện xếp hoặc thiếu dữ kiện.
- Thời gian từ lúc nhận kiện vào luồng ngoại lệ đến khi có phương án xác nhận và đến khi thực sự xuất kho.
- Số kiện nằm chờ quá hạn kiểm tra lại, phân theo vị trí kho và người phụ trách.
- Tỷ lệ mở lại chuyến/bảng kê và số sai lệch phát sinh sau mở lại.
- Số trường hợp chỗ đã giữ nhưng không sử dụng, hoặc tải thực lệch so với tải đã cam kết.
- Tác động đến cam kết giao, không chỉ tác động đến giờ rời kho của một chuyến.

Cần định nghĩa mẫu số và đơn vị. Một kiện được xét ba phương án không phải ba kiện lỡ chuyến; có thể tính một ca ngoại lệ với ba lần đánh giá. Một kiện bỏ lỡ hai chuyến là hai sự cố theo chuyến nếu mục tiêu đo độ tin cậy chuyến, nhưng chỉ là một kiện đang tồn nếu mục tiêu quản lý hàng chờ.

Không kết luận kho xử lý kém chỉ vì số kiện đến muộn cao. Cần đối chiếu điểm phát sinh trễ ở chặng trước, thay đổi giờ chốt, độ tin cậy thời gian quét và độ chính xác số đo. Ngược lại, không lấy “mất kết nối” làm lý do chung khi không có bằng chứng.

## Lỗi thường gặp và cách sửa

| Lỗi / biểu hiện sai | Nguyên nhân hoặc hệ quả vận hành | Cách sửa cụ thể |
|---|---|---|
| Lấy giờ tạo vận đơn làm giờ kiện đến | Thông tin đi trước hàng; kiện có thể bị đưa vào chuyến dù thực tế đến sau chốt | Dùng sự kiện nhận tại khu gom theo quy tắc, giữ cả giờ hiện trường và giờ hệ thống nhận. Ví dụ: tạo vận đơn 14:00, nhận đủ điều kiện 14:34 → xét sau chốt 14:30 |
| Còn 10 kg nên nhận thêm kiện khi hết vị trí | Chỉ kiểm tra khối lượng làm bảng kê có hàng không thể xếp | Kiểm đồng thời kg, m³, vị trí và điều kiện thực; còn 10 kg, 0,10 m³, 0 vị trí → từ chối giữ chỗ kiện cần một vị trí |
| Có chỗ dự kiến hoặc đã duyệt là ghi đã xếp | Trộn kế hoạch với thực hiện, làm mất dấu hàng vẫn ở ô chờ | Chỉ ghi giữ chỗ khi chỗ được xác nhận; đã xếp cần quét hợp lệ, đã bàn giao cần bên nhận xác nhận danh sách thực |
| Hủy phân bổ trên màn hình rồi giải phóng tải của kiện còn trên xe | Chưa dỡ vật lý nhưng đã bán lại chỗ, gây quá tải hoặc sai kiểm đếm | Kiện đã xếp phải có bằng chứng dỡ và tiếp nhận tại kho; chỉ giảm tải thực một lần khi chuỗi được xác minh |
| Cộng mỗi lần quét thành một kiện, hoặc trừ lại tải khi sự kiện dỡ cũ đến muộn | Gửi lại khi mất mạng và thứ tự đồng bộ bị nhầm thành hành động vật lý mới | Đối chiếu mã kiện, chuyến, lần thao tác và bằng chứng trước/sau; quét trùng giữ nhật ký nhưng không đổi tổng; mâu thuẫn chuyển đối soát |
| Mở lại chuyến chỉ vì xe chưa báo rời kho | Trạng thái kết nối chậm có thể che việc xe đã đi; bảng kê cũ không còn khớp | Xác minh xe còn tại kho, quyền mở nhận, tải và thời gian thao tác; lập phiên bản bảng kê mới và xác nhận lại bàn giao nếu thay đổi |
| Tách ba kiện đi hai chuyến rồi chia đều COD hoặc ghi giao một phần | Nhầm luồng trung chuyển với kết quả giao cuối, dẫn đến thu thiếu/thu trùng | Giữ liên kết vận đơn với từng kiện; dùng điều kiện giao và căn cứ COD được duyệt. Bảng kê trung chuyển không thay bằng chứng giao hàng hoặc bảng kê tiền |

## Bài thực hành

Các bài dưới đây là **bốn ca độc lập**, không cộng tải hay nối thời gian giữa các bài. Các giới hạn là giả định đã được vận hành xác nhận cho hàng thông thường; không có ràng buộc xếp khác ngoài dữ kiện nêu trong từng ca.

### Bài 1. Kiện đến đúng mốc chốt

Chuyến T-301 chốt nhận xếp 13:00, bao gồm đúng mốc này; xe chưa chốt bảng kê. Giới hạn 600 kg, 3,00 m³, 12 vị trí; đang cam kết 570 kg, 2,60 m³, 11 vị trí. K-11 đủ điều kiện tại khu gom đúng 13:00, cần 20 kg, 0,20 m³ và một vị trí, chưa được giữ chỗ hoặc xếp. Không có yêu cầu cạnh tranh.

**Yêu cầu đầu ra:** Tính tải sau khi giữ chỗ và phần còn lại; kết luận có đến muộn không; nêu bằng chứng cần thêm để chuyển từ giữ chỗ sang đã xếp và đã bàn giao. Không dùng thời điểm rời xe làm giờ chốt nhận xếp.

### Bài 2. Mất kết nối, quét trùng và hết vị trí

Một chuyến có giới hạn 800 kg, 4,00 m³ và 20 vị trí. Tải cam kết hiện tại là 760 kg, 3,70 m³, 19 vị trí. Giờ chốt nhận xếp 16:00, bao gồm đúng mốc chốt. Chưa có sai lệch tải hoặc điều kiện xếp khác.

- K-21: 20 kg, 0,20 m³, một vị trí; đủ điều kiện tại khu gom lúc 15:58.
- K-22: 10 kg, 0,05 m³, một vị trí; thiết bị ghi tại khu gom lúc 15:59 nhưng đến 16:06 mới đồng bộ.
- K-23: 5 kg, 0,03 m³, một vị trí; đủ điều kiện lúc 16:04.
- K-21 được giữ chỗ trước khi hai kiện còn lại được xét. Sau đó K-21 bị quét xếp hai lần, chưa có thao tác dỡ.
- Lúc 16:07, chuyến đã chốt bảng kê và đang chờ xuất phát, chưa có bằng chứng đã rời kho.

Hãy xác định: tải còn lại, lý do xử lý K-22/K-23, bằng chứng cần cho K-22, điều kiện nếu muốn mở lại chuyến và các trạng thái không được tự động phát sinh.

**Yêu cầu đầu ra:** Trình bày một bảng kết luận cho K-21/K-22/K-23, phép tính tải sau K-21 và danh sách điều kiện mở lại bảng kê. Phân biệt giờ sự kiện với giờ đồng bộ trong bằng chứng K-22.

### Bài 3. Dỡ chuyển chuyến nhưng sự kiện về sai thứ tự

T-404 giới hạn 500 kg, 2,00 m³, 10 vị trí; tải thực đã đối soát là 450 kg, 1,80 m³, 9 vị trí, trong đó **đã bao gồm** K-31 nặng 30 kg, 0,10 m³, một vị trí. Không còn giữ chỗ chưa xếp. Điều phối được duyệt mở nhận đến 17:15, xe vẫn ở kho; K-31 được phép dỡ và chuyển chuyến để nhận K-32 (25 kg, 0,15 m³, một vị trí). Bằng chứng K-31 gồm:

- E-1: dỡ khỏi T-404 lúc 17:05, hệ thống nhận lúc 17:10; đúng tổ xếp dỡ, có xác nhận dỡ.
- E-2: nhận vào ô C-04 lúc 17:06, hệ thống nhận lúc 17:07; tổ kho xác nhận giữ.
- E-1 được gửi lại lúc 17:11, cùng mã sự kiện, không có lần dỡ vật lý mới.
- K-32 chỉ được giữ chỗ và xếp sau khi đối soát xong E-1/E-2; quét xếp lúc 17:12 được chấp nhận. K-31 không được xếp lại T-404.

**Yêu cầu đầu ra:** Nêu phản ứng khi chỉ có E-2, tính tải sau dỡ và sau xếp K-32, xử lý bản gửi lại E-1 và chỉ ra trách nhiệm K-31 cùng bằng chứng cần trước khi chốt bảng kê mới.

### Bài 4. Tổng hợp tách chuyến, giao một phần và lệch COD

VD-90 liên kết K-91/K-92, tổng COD 900.000 đồng. Điều kiện đã duyệt: cho phép đi khác chuyến trung chuyển nhưng chỉ giao và thu toàn bộ COD khi đủ hai kiện; không có quy tắc thu một phần. K-91 đã bàn giao cho T-610; K-92 đến sau chốt, vẫn tại ô C-07 của kho A, tổ kho giữ. Chưa xác nhận được chuyến thay thế bảo vệ hạn dịch vụ.

Trong lúc xử lý K-92, phát hiện bản ghi lần giao cuối của K-91 do kho B tổ chức: bằng chứng giao thực tế chỉ thể hiện một kiện, người giao khai đã thu 450.000 đồng, bảng kê COD cũng ghi 450.000 đồng. Chưa có kết quả kiểm đếm tiền thực và chưa xác minh điều kiện giao sai được xử lý thế nào. Đây là sai lệch đã xảy ra cần lưu vết, không được xóa bằng chứng để khôi phục một lịch sử đẹp.

**Yêu cầu đầu ra:** Lập tối thiểu năm quy tắc xử lý và bốn tiêu chí Given–When–Then bao phủ theo dõi hai kiện, rủi ro trễ, không ghi toàn bộ vận đơn đã hoàn tất, điều tra giao thiếu và đối soát tiền. Tính chênh giữa COD theo hồ sơ với số khai/bảng kê; chỉ rõ điều gì chưa thể kết luận về khoản tiền thực thu hoặc còn phải thu.

<details>
<summary>Đáp án gợi ý Bài thực hành 1–4</summary>

**Bài 1.** K-11 không đến muộn vì quy tắc bao gồm 13:00. Sau xác nhận giữ chỗ: 590 kg, 2,80 m³, 12 vị trí; còn 10 kg, 0,20 m³, 0 vị trí. Kiện thỏa cả ba chỉ tiêu tại thời điểm xét, nhưng kết quả mới là giữ chỗ. Muốn ghi đã xếp cần bằng chứng thao tác thực trên T-301; muốn ghi đã bàn giao cần bảng kê thực khớp và bên nhận xác nhận theo quy tắc trách nhiệm. Không phát sinh kết quả giao cho người nhận.

**Bài 2.** Sau khi nhận K-21, tải cam kết là 780 kg, 3,90 m³, 20 vị trí; còn 20 kg, 0,10 m³ nhưng không còn vị trí. Hai lần quét không biến K-21 thành hai kiện, nên không được cộng thêm tải lần nữa.

K-22 cần xác minh thời điểm và bằng chứng ngoại tuyến. Nếu hợp lệ, kiện được xem là đến trước chốt theo giả định đề bài, nhưng vẫn thiếu vị trí. Nếu không xác minh được, cần giữ kiểm tra thời điểm, không tự sửa lùi giờ. K-23 đến sau chốt và cũng không còn vị trí.

Muốn mở lại chuyến lúc 16:07 phải xác nhận xe còn tại kho, có quyền mở lại, có phương án tạo vị trí hợp lệ, đủ thời gian hoàn tất và xác nhận lại bảng kê/bàn giao liên quan. Chỉ đổi trạng thái “đã chốt” về “đang xếp” không đáp ứng các điều kiện đó.

K-22 và K-23 phải có vị trí chờ, người theo dõi và bước xử lý tiếp. Không tự ghi “đã xuất kho”, “giao thất bại”, “đã thu COD” hoặc “đổi chuyến thành công” khi chưa có bằng chứng tương ứng.

| Kiện | Kết luận | Bước tiếp theo |
|---|---|---|
| K-21 | Giữ chỗ rồi đã xếp một lần; không cộng tải khi quét lại | Đối chiếu bảng kê, bằng chứng bàn giao và tải thực |
| K-22 | Chờ xác minh thời điểm; nếu hợp lệ thì trước chốt nhưng thiếu vị trí | Giữ tại ô chờ, tìm tải khác hoặc phương án mở lại hợp lệ |
| K-23 | Sau chốt và thiếu vị trí | Giữ chờ có người xử lý, đánh giá phương án theo hạn dịch vụ |

Chứng cứ K-22 gồm sự kiện gốc, thiết bị/đồng hồ và vị trí tin cậy, người nhận, dấu vết ngoại tuyến; giờ nhận 16:06 chỉ giải thích đồng bộ muộn, không tự phủ định hay chứng minh giờ đến 15:59.

**Bài 3.** Khi mới có E-2, lưu việc tổ kho đã xác nhận giữ tại C-04 nhưng đánh dấu chuỗi dỡ chưa đủ; không tự trừ tải hoặc kéo hiện trạng về xe chỉ theo thứ tự nhận. Khi E-1/E-2 được đối chiếu hợp lệ, tải sau dỡ là 420 kg, 1,70 m³, 8 vị trí. Sau giữ chỗ rồi xếp K-32, tải cam kết và tải thực là 445 kg, 1,85 m³, 9 vị trí; còn 55 kg, 0,15 m³, một vị trí. Gửi lại E-1 không trừ thêm vì không có hành động dỡ mới. K-31 thuộc tổ kho tại C-04, chờ phân bổ mới có hạn rà soát; không tiếp tục chiếm tải thực T-404 sau dỡ hợp lệ. Trước chốt phiên bản bảng kê mới phải khớp nhật ký dỡ/xếp, vị trí kho, phân bổ K-31 đã kết thúc trên T-404 và xác nhận của bên nhận bàn giao đối với danh sách sửa đổi. Phê duyệt mở nhận còn hiệu lực chỉ cho phép thao tác, không thay các chứng cứ này.

**Bài 4.** Một bộ quy tắc đạt yêu cầu gồm:

1. Theo dõi riêng K-91 theo chuỗi giao thực ở kho B và K-92 tại C-07; quan hệ VD-90 không làm hai kiện có cùng vị trí hoặc kết quả.
2. Giữ ngoại lệ K-92 mở, có tổ kho giữ, người điều phối và hạn rà soát; báo rủi ro trễ theo quyền, không hứa chuyến chưa xác nhận.
3. Chặn ghi toàn bộ VD-90 giao thành công; ghi nhận thực tế K-91 đã giao một kiện nhưng **giao thiếu/sai điều kiện đang đối soát**, không giả vờ hàng chưa giao hoặc đã giao đủ.
4. Giữ bằng chứng giao và các số tiền gốc; mở ngoại lệ giao nhận lẫn tiền, không sửa bảng kê xếp chuyến để bù sai lệch.
5. Không tự gán 450.000 đồng cho K-91 hoặc thu tiếp 450.000 đồng khi K-92 giao. Cần xác minh tiền thực, điều kiện xử lý giao sai và quyết định được phép trước khi xác định số thu tiếp/hoàn hoặc điều chỉnh.
6. Đối chiếu bản ghi người giao, bằng chứng giao hàng, bảng kê COD và tiền bàn giao; mọi điều chỉnh phải có lý do, người duyệt và liên kết bản gốc.

Chênh hồ sơ 900.000 đồng với số khai/bảng kê 450.000 đồng là **450.000 đồng**, một chênh lệch cần giải trình. Bản khai khớp bảng kê chưa chứng minh đã kiểm đếm nhận đủ 450.000 đồng; cũng chưa đủ căn cứ kết luận số còn phải thu hợp lệ là 450.000 đồng vì điều kiện giao toàn bộ đã bị vi phạm.

| Mã | Given | When | Then |
|---|---|---|---|
| BT4-01 | K-92 còn C-07, chưa có chuyến thay thế xác nhận | Điều phối xem VD-90 | Thấy vị trí, tổ giữ, rủi ro trễ và hạn rà soát; không ghi K-92 đã xuất kho theo K-91 |
| BT4-02 | Bằng chứng chỉ có K-91 và điều kiện yêu cầu đủ hai kiện | Nhận kết quả giao một kiện | Lưu thực tế, mở sai lệch giao thiếu; không chuyển toàn bộ vận đơn thành giao đủ |
| BT4-03 | COD hồ sơ 900.000 đồng, khai/bảng kê 450.000 đồng | Đối soát COD | Hiển thị chênh 450.000 đồng cùng trạng thái chưa kiểm tiền; không chia COD theo số kiện |
| BT4-04 | Chưa có quyết định xử lý giao sai và tiền thực | Chuẩn bị giao K-92 | Không tự tạo nghĩa vụ thu 450.000 đồng; chuyển xác minh/phê duyệt theo quy trình, giữ liên kết hồ sơ |

</details>

## Câu hỏi tự kiểm tra

1. Vì sao hai kiện cùng không lên được chuyến nhưng một kiện phải mang lý do đến muộn, kiện kia mang lý do thiếu tải?
2. Khi kiện từ giữ chỗ chuyển sang đã xếp, tải cam kết có tăng thêm không? Tại sao?
3. Sự kiện ghi tại hiện trường trước chốt nhưng đồng bộ sau khi xe rời kho cho phép kết luận những gì, và chưa cho phép kết luận gì?
4. Nếu chỉ thay mã chuyến trên màn hình, ai đang chịu trách nhiệm giữ kiện? Cần thêm bằng chứng gì để chuyển trách nhiệm?
5. Vì sao không được xóa lần quét sai hoặc xử lý mọi lần quét cùng mã như bản trùng vô hại?
6. Tách chuyến hai kiện của cùng vận đơn có tự tạo một lần giao hoặc một phần COD không? Khi phát hiện lệch tiền cần đối chiếu những gì?

<details>
<summary>Đáp án gợi ý Câu hỏi tự kiểm tra 1–6</summary>

1. **Lý do phải bám dữ kiện tại thời điểm xét.** Kiện đến trước chốt vẫn có thể thiếu vị trí; kiện sau chốt có thể còn tải nhưng cần cửa ngoại lệ. Gộp hai lý do sẽ dẫn đến sai người xử lý và sai biện pháp phòng ngừa; khi đồng thời xảy ra thì lưu lý do chính cùng điều kiện kèm theo.
2. **Không tăng lần nữa nếu giữ chỗ vẫn còn hiệu lực và tải không đổi.** Kiện rời tập giữ chỗ chưa xếp để vào tập đã xếp; cộng cả hai sẽ đếm cùng một kiện hai lần. Nếu số đo thay đổi, phải đánh giá lại tải có chứng cứ thay vì coi đó là tăng do quét.
3. **Chỉ có thể xác nhận đến trước chốt khi dấu giờ và bằng chứng nhận đủ tin cậy.** Chưa chứng minh có chỗ, đã xếp hay đã bàn giao; càng không cho phép thêm mới vào chuyến đã rời. Chỉ bổ sung lịch sử thực xếp nếu có chứng cứ kiện đã lên trước đó, qua đối soát có dấu vết.
4. **Trách nhiệm vẫn thuộc bên đã giữ hợp lệ gần nhất theo thỏa thuận vận hành.** Đổi mã chuyến là kế hoạch, chưa phải bàn giao vật lý. Cần kiểm tra vị trí thực, bằng chứng xếp/dỡ và danh sách cùng xác nhận của bên nhận tại mốc chuyển trách nhiệm đã định.
5. **Cần giữ dấu vết để giải thích lịch sử và phát hiện lỗi định danh.** Cùng mã có thể là gửi lại, xếp lại sau dỡ, hoặc hai vật thể mang cùng nhãn. Chỉ bỏ tác động đếm khi xác minh là trùng cùng hành động; mâu thuẫn phải kiểm tra, không xóa để ép khớp số liệu.
6. **Không.** Tách chuyến chỉ thay luồng trung chuyển; giao một phần và thu tiền phải theo điều kiện riêng được duyệt. Lệch tiền cần đối chiếu từng lần giao, bằng chứng giao thực, số tiền người giao ghi, bảng kê COD, tiền thực bàn giao và điều chỉnh được phép; không sửa số kiện xếp để che chênh.

</details>

## Checklist nghiệm thu

- [ ] Đã định nghĩa sự kiện “đủ điều kiện tại khu gom”, mốc chốt áp dụng, múi giờ và quy tắc đúng bằng giờ chốt.
- [ ] Có trường lưu giờ hiện trường, giờ hệ thống nhận và căn cứ xác minh khi ngoại tuyến/đồng hồ sai.
- [ ] Kiểm tải từng chiều kg, m³, vị trí và điều kiện xếp; không cộng chéo đơn vị hoặc đếm cả vật chứa lẫn kiện con hai lần.
- [ ] Tải đã xếp và giữ chỗ chưa xếp tách rời; hai yêu cầu tranh vị trí cuối không cùng được xác nhận.
- [ ] Lý do đến muộn/thiếu tải/thiếu dữ kiện tách khỏi phương án đổi chuyến; từng kiện có quyết định riêng.
- [ ] Kiện chờ có mã vị trí, bên giữ, người xử lý và hạn rà soát; chuyến dự kiến chưa xác nhận không bị ghi thành đã đổi thành công.
- [ ] Đổi chuyến không tạo hai phân bổ hiệu lực cùng chặng; chỉ giải phóng tải thực sau dỡ hợp lệ, không chỉ vì hủy trên màn hình.
- [ ] Quét trùng không cộng/trừ tải lặp; sự kiện sai thứ tự hoặc mâu thuẫn được đối soát mà không xóa bản gốc.
- [ ] Mở chuyến đã chốt có quyền duyệt, xác minh xe chưa rời, tải/thời gian khả thi và phiên bản bảng kê xác nhận lại.
- [ ] Không thêm kiện mới còn ở kho vào lịch sử thực xếp của chuyến đã rời; bổ sung bằng chứng cũ có quy trình điều chỉnh riêng.
- [ ] Tiêu chí nghiệm thu đối chiếu nhật ký quét, phân bổ, vị trí và bảng kê bàn giao; có ca không đủ phương án bảo vệ hạn dịch vụ.
- [ ] Tách chuyến không tự tạo giao một phần hoặc chia COD; khi giao thiếu/thu lệch có bằng chứng giao, bảng kê tiền và trạng thái chờ xác minh rõ ràng.

## Kết luận

Xử lý kiện đến sau giờ chốt hoặc chuyến đã đủ tải là bài toán bảo toàn ba sự thật: hàng đang ở đâu, chuyến thực sự còn nhận được gì và ai đang chịu trách nhiệm. Phân tích tốt không chỉ chọn chuyến thay thế; còn giữ được lịch sử quyết định, phân biệt chỗ dự kiến với tải thực, bảo vệ cam kết dịch vụ và ngăn trạng thái giao hàng hay COD phát sinh sai từ một thao tác đổi chuyến.

## Tài liệu tham khảo

Các nguồn dưới đây hỗ trợ chuẩn hóa định danh, sự kiện và điều kiện xếp tải. Giờ chốt, quyền mở lại chuyến, cam kết dịch vụ và điều kiện COD trong bài là quy tắc vận hành cần được doanh nghiệp phê duyệt, không được suy ra như một mốc chung từ tiêu chuẩn.

1. [GS1 — EPCIS và Core Business Vocabulary (CBV)](https://www.gs1.org/standards): Tìm bộ tiêu chuẩn EPCIS/CBV để tra cách mô tả sự kiện quan sát, thời điểm, địa điểm và ngữ cảnh nghiệp vụ; hữu ích khi phân biệt giờ thao tác với giờ ghi nhận để đối soát quét muộn.
2. [GS1 — GS1 Logistic Label Guideline](https://www.gs1.org): Tìm hướng dẫn nhãn logistics và mã SSCC để tra định danh đơn vị logistics, liên kết nhãn với luồng thông tin và kiểm soát nhận dạng khi gom/xếp hoặc quét trùng; không thay mã kiện của doanh nghiệp một cách tự động.
3. [UNECE — IMO/ILO/UNECE Code of Practice for Packing of Cargo Transport Units (CTU Code)](https://unece.org): Tìm CTU Code, đặc biệt phần lập kế hoạch đóng/xếp và hoàn tất đóng đơn vị vận tải, để rà giới hạn tải, phân bố và khả năng xếp thực tế; số kg còn lại không tự chứng minh một kiện có thể được nhận thêm.
