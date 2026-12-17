# Thực hành phát hiện hai mã hàng đang mô tả cùng một mặt hàng bán được

> Trọng tâm là chứng minh hai mã có đang dẫn tới cùng một lựa chọn mua và cùng tài nguyên đáp ứng hay không, chứ không chỉ tìm những tên hàng giống nhau. Nguyên tắc cốt lõi: xử lý mã trùng không được nhân đôi tồn, áp ưu đãi hai lần, sửa giá của đơn đã chốt hoặc làm mất căn cứ trả hàng của khách.

## Mục tiêu học tập

- Phân biệt mã trùng thật, bí danh hợp lệ, gói bán khác quy cách và hai chào bán của những bên khác nhau.
- Lập hồ sơ bằng chứng để kết luận một cặp mã là trùng, khác biệt hoặc chưa đủ dữ kiện.
- Theo dõi tác động của kết luận tới giỏ hàng, giá, quyền dùng ưu đãi và giữ hàng ở cấp dòng.
- Tính số tiền phải trả, số lượng tài nguyên được giữ và tiền hoàn mà không sử dụng nhầm dữ liệu hiện tại cho giao dịch cũ.
- Viết tiêu chí nghiệm thu cho hai khách cùng mua đơn vị cuối qua hai mã khác nhau và cho yêu cầu đặt hoặc hoàn bị gửi lại.

## 1. Nhiệm vụ thực hành: tìm đúng đối tượng đang bị nhân bản

Trong cửa hàng trực tuyến, một mặt hàng có thể có mã mới sau chuyển dữ liệu, mã nhà cung cấp, mã nội bộ hoặc mã hiển thị của kênh bán. Nhiều mã không tự động chứng minh dữ liệu sai. Vấn đề bắt đầu khi hệ thống coi hai tên gọi của cùng một đối tượng là hai nguồn hàng, hai lượt dùng ưu đãi hoặc hai quyền trả độc lập.

Bài này tập trung vào phân tích nghiệp vụ trong phạm vi một cửa hàng. Không yêu cầu sửa cơ sở dữ liệu, hợp nhất hồ sơ khách hay chạy công cụ làm sạch. Sản phẩm bàn giao là bộ bằng chứng, quyết định và kết quả mong đợi mà nhóm triển khai có thể kiểm chứng trước khi thay đổi cách nhận diện hàng.

Các bảng, mã, giá và chính sách dưới đây là dữ liệu giả định phục vụ học tập. Những kết luận chỉ có hiệu lực trong phạm vi và giả định đã nêu, không phải quy tắc bắt buộc cho mọi hệ thống bán hàng.

### 1.1. Bốn lớp thường bị gọi chung là “mã hàng”

| Lớp | Câu hỏi cần trả lời | Ví dụ trong bài | Không được suy ra |
|---|---|---|---|
| Sản phẩm gốc | Khách đang xem dòng sản phẩm nào? | Bình giữ nhiệt T5 | Mọi dung tích và màu đều thay thế cho nhau |
| Mặt hàng bán được | Khách nhận chính xác cấu hình, quy cách và lượng gì khi mua một đơn vị? | Một bình T5 xanh dương 500 ml, nắp R2 | Mã khác tên là hàng khác, hoặc tên giống là hàng giống |
| Mã nhận diện/bí danh | Hệ thống hoặc đối tác gọi đối tượng đó bằng mã nào? | `BT-X-500` và mã cũ `MIG-071` | Mỗi mã tạo thêm một nguồn tồn độc lập |
| Chào bán và điều kiện của dòng | Ai bán, giá nào, ưu đãi nào, cấu hình thêm gì? | Cửa hàng Mộc bán một bình với giá đã chốt | Cùng vật phẩm nghĩa là mọi dòng đơn được gộp, mọi mức giá được thay thế |

Phải nêu lớp đang so sánh trước khi ghi kết luận. Hai nhà bán có thể bán cùng mẫu bình nhưng không cùng nguồn tồn và trách nhiệm. Hai dòng trong một đơn có thể cùng mặt hàng nhưng khác giá đã chốt hoặc nội dung khắc, nên vẫn phải theo dõi riêng.

### 1.2. Ba kết quả hợp lệ của một lượt đối chiếu

- **Trùng đã được chứng minh:** các đặc điểm quyết định cam kết bán khớp, phạm vi so sánh khớp, và có bằng chứng liên kết hai mã tới cùng mặt hàng.
- **Khác biệt có ý nghĩa:** ít nhất một yếu tố làm thay đổi thứ khách được nhận hoặc chủ thể chịu trách nhiệm, chẳng hạn dung tích, số chiếc trong gói, tình trạng hàng hoặc nhà bán.
- **Chưa đủ dữ kiện:** có dấu hiệu giống nhưng thiếu căn cứ về quy cách, phiên bản hoặc nguồn hàng. Kết quả này là một hàng chờ xác minh, không phải giấy phép tự gộp cho gọn.

Giữ lại lý do cho cả ba kết quả. “Tên gần giống 95%” có thể giúp chọn ứng viên cần xem, nhưng không đủ làm quyết định về hàng hoặc tiền.

## 2. Bộ dữ kiện của cửa hàng Mộc

### 2.1. Danh sách mã cần đối chiếu

Cửa hàng Mộc có nhà sản xuất giả định Vân Châu, model T5. Trong bài, ký hiệu `BLU` nghĩa là màu xanh dương theo đúng bảng màu của nhà sản xuất, không phải mọi tên màu có chữ “xanh”.

| Mã bản ghi | Mã bán đang thấy | Mô tả trong danh mục | Quy cách một đơn vị bán | Bên bán | Giá đang hiển thị |
|---|---|---|---|---|---:|
| A | `BT-X-500` | T5, BLU, 500 ml, nắp R2, hàng mới | 1 bình | Mộc | 200.000 đồng |
| B | `MIG-071` | Bình T5 Blue 0,5 l, R2, hàng mới | 1 bình | Mộc | 195.000 đồng |
| C | `GOI-T5-X2` | Gói hai T5 BLU 500 ml, nắp R2 | 2 bình, ghép từ nguồn bình lẻ | Mộc | 360.000 đồng/gói |
| D | `BT-X-750` | T5, BLU, 750 ml, nắp R2 | 1 bình | Mộc | 250.000 đồng |
| E | `NB2-T5-500` | T5, BLU, 500 ml, nắp R2 | 1 bình | Nhà bán Hai | 198.000 đồng |
| F | `BT-X-500-R1` | T5, “xanh”, 500 ml, chưa rõ nắp R1/R2 | 1 bình | Mộc | 190.000 đồng |
| G | `BT-X-500-KHAC` | Bình BLU 500 ml kèm nội dung khắc của khách | 1 bình và 1 dịch vụ khắc | Mộc | Giá bình cộng phí cấu hình |

Không coi giá lệch 5.000 đồng giữa A và B là bằng chứng vật phẩm khác nhau. Nhưng cũng không lấy kết luận vật phẩm giống nhau để tự áp giá A lên mọi đơn B trước đó. Lớp nhận diện và lớp điều kiện thương mại phải được giải quyết bằng hai quyết định riêng.

### 2.2. Bằng chứng được cung cấp cho ca này

| Mã bằng chứng | Nội dung đã xác minh trong dữ kiện | Giá trị đối với quyết định |
|---|---|---|
| M1 — Phiếu chuyển mã | `MIG-071` là mã cũ của đúng mặt hàng `BT-X-500`; cùng nhà sản xuất, model, BLU, 500 ml, nắp R2, hàng mới, bán một bình | Cho phép kết luận A/B là hai mã của cùng mặt hàng trong phạm vi Mộc |
| M2 — Bảng màu và quy đổi | `Blue` trong hồ sơ B được ánh xạ chính xác tới `BLU`; 0,5 l bằng 500 ml | Giải quyết khác biệt cách ghi, không dùng suy đoán từ tên |
| M3 — Hồ sơ nguồn tồn | A/B đều đọc cùng nguồn `POOL-T5-BLU-500-R2`, cùng chứng từ nhận hàng và cùng các khoản giữ; B là góc nhìn chuyển tiếp, không phải lô nhập thứ hai | Chặn cộng hai bản hiển thị thành hai nguồn tồn |
| M4 — Định mức gói | Mỗi `GOI-T5-X2` tiêu thụ đúng 2 bình từ nguồn chung; không có hộp đóng sẵn hay kho gói riêng trong bài | C là quy cách bán khác, không phải bí danh của một bình |
| M5 — Chính sách mã mới | Khi tạo bản tính mới của Mộc, A là mã chính, B được nhận diện như bí danh; giá bình lẻ hiện hành là 200.000 đồng | Xác định cách tính đơn mới, vẫn cần khách xác nhận nếu giỏ cũ đổi tiền |
| M6 — Hồ sơ F | Chưa có xác nhận phiên bản nắp và màu chuẩn | Giữ F ở trạng thái chưa đủ dữ kiện, không tự nối vào nguồn A/B |

Các mã bằng chứng là nhãn của bộ thực hành, không phải đường dẫn tài liệu có thật. Khi áp dụng ngoài bài, BA cần thay chúng bằng nguồn đã xác minh và người có quyền xác nhận.

### 2.3. Nguồn tồn chung trước giao dịch chính

Các giá trị dưới đây là số **bình**, không phải số gói bán. Cột đã giữ không bao gồm phần cách ly và không chồng lên cột cách ly trong dữ kiện này.

| Kho | Tồn vật lý | Đã giữ cho đơn khác | Cách ly, chưa bán | Khả dụng để nhận mới |
|---|---:|---:|---:|---:|
| K-HN | 6 | 1 | 1 | 4 |
| K-HCM | 3 | 0 | 0 | 3 |
| **Tổng** | **9** | **1** | **1** | **7** |

Trong phạm vi bài: `khả dụng = tồn vật lý − đã giữ − cách ly`. Hai màn hình A và B cùng hiển thị dữ liệu từ bảng này. Tổng khả dụng là **7 bình**, không phải 14 bình vì có hai mã, cũng không phải 7 bình cộng thêm “tồn gói”.

Khoản giữ 1 bình tại K-HN thuộc một đơn trước đó và có cùng mã giữ trên cả hai góc nhìn A/B. Đây là **một khoản giữ được hiển thị hai lần**, không phải hai khoản giữ cần trừ hai lần.

Nếu hồ sơ thực tế cho thấy hai chứng từ nhập hàng khác nhau với các đơn vị vật lý riêng, không được xóa một chứng từ chỉ vì cùng mặt hàng. Kết luận mã trùng không đồng nghĩa mọi bản ghi tồn đều là bản sao. Bài này đã cho M3 để chứng minh quan hệ góc nhìn chung; thiếu M3 phải xác minh riêng.

## 3. Cách đối chiếu: từ ứng viên tới quyết định có thể kiểm chứng

### 3.1. Chốt phạm vi trước khi so sánh

Ghi một câu phạm vi: “Đối chiếu các mã của Mộc, cho một bình T5 BLU 500 ml, nắp R2, hàng mới, không cá nhân hóa”. Câu này loại việc vô tình gộp E của nhà bán khác hoặc G có dịch vụ khắc vào nhóm bình lẻ thông thường.

Tiếp theo, xác định điểm sử dụng của kết luận: tìm sản phẩm, tính giỏ mới, giữ tài nguyên, tra cứu đơn cũ hay nhận trả. Cùng một ánh xạ mã có thể phục vụ tra cứu, nhưng không đủ để quyết định thay đổi tiền đã chốt.

### 3.2. Chuẩn hóa cách biểu diễn, không chuẩn hóa mất khác biệt

| Khác biệt nhìn thấy | Có thể coi tương đương khi nào? | Cần giữ điều gì? |
|---|---|---|
| `0,5 l` và `500 ml` | Đơn vị và phép đổi được xác nhận | Giá trị, đơn vị gốc và ý nghĩa dung tích |
| `Blue` và `BLU` | Có bảng màu hoặc nguồn xác nhận cùng màu cụ thể | Mã màu chuẩn; không gộp xanh dương với xanh lá |
| Viết hoa, dấu cách, thứ tự tên | Chỉ là khác biệt trình bày, các đặc điểm khác đã khớp | Định danh không phụ thuộc tên hiển thị |
| Một bình và một gói hai bình | Không tương đương về đơn vị bán | Số bình trên đơn vị bán và định mức lấy nguồn |
| Nắp R1 và R2 | Chỉ tương đương nếu có quyết định kỹ thuật/nghiệp vụ chứng minh không đổi cam kết; bài chưa có | Phiên bản thật, điều kiện thay thế và lịch sử |
| Hàng mới và hàng đã mở hộp | Không tự tương đương | Tình trạng hàng, giá và chính sách hậu mãi tương ứng |

Không xóa đơn vị, phiên bản hoặc số chiếc chỉ để tên trở nên giống. Cần so sánh nghĩa của trường, không chỉ chuỗi đã bỏ dấu và ký tự đặc biệt.

### 3.3. Lập hồ sơ kết luận cho từng cặp

| Cặp so sánh | Kết luận trong bài | Bằng chứng và lý do | Tác động được phép đề xuất |
|---|---|---|---|
| A/B | Cùng mặt hàng; B là bí danh cũ của A | M1, M2, M3 | Nhận diện chung trong giao dịch mới; giữ truy vết mã gốc |
| A/C | Khác đơn vị bán, dùng chung tài nguyên | Một bình so với gói hai bình, có M4 | Dùng định mức 1 và 2 khi giữ; không thay gói thành một bình |
| A/D | Khác mặt hàng | Dung tích 500 ml so với 750 ml | Không gộp mã hoặc tự thay hàng |
| A/E | Cùng cấu hình vật phẩm nhưng khác chào bán và nguồn trách nhiệm | Bên bán khác; không có bằng chứng chung nguồn | Không lấy tồn hoặc tiền của bên này bù sang bên kia |
| A/F | Chưa đủ dữ kiện | M6 thiếu phiên bản và màu chuẩn | Giữ ứng viên để xác minh; không tự gộp |
| A/G | Có thể cùng phôi vật lý, nhưng cấu hình bán có dịch vụ thêm | Nội dung khắc và phí cấu hình của từng dòng | Theo dõi nghĩa vụ khắc riêng; không gộp hai dòng khác nội dung |

Một hồ sơ kết luận cần ghi phạm vi, mã liên quan, bằng chứng, phần còn thiếu, kết quả và nơi chịu ảnh hưởng. Người duyệt quyết định phải được xác định trong quy trình thực tế; điểm số giống tên không thay vai trò này.

### 3.4. Luồng quyết định mẫu

```mermaid
flowchart TD
    A["Chọn hai mã nghi mô tả cùng hàng"] --> B["Chốt nhà bán và đơn vị bán đang xét"]
    B --> C["Đối chiếu cấu hình và quy cách có bằng chứng"]
    C --> D{"Có khác biệt làm đổi cam kết?"}
    D -->|Có| E["Giữ hai đối tượng và ghi lý do khác"]
    D -->|Chưa thấy| F{"Đã đủ bằng chứng tương đương?"}
    F -->|Chưa| G["Giữ ứng viên để xác minh"]
    F -->|Đủ| H["Lập ánh xạ mã chính và bí danh"]
    H --> I["Đối chiếu nguồn tồn và khoản giữ thực tế"]
    I --> J["Đánh giá giỏ mới và điều kiện thương mại"]
    J --> K["Khách xác nhận mọi thay đổi cần thiết"]
    K --> L["Giữ tài nguyên chung theo định mức"]
    L --> M["Chốt dòng và giữ dấu mã gốc cho hậu mãi"]
```

Sơ đồ không có bước “xóa mã cũ”. Việc ngừng cho tạo chào bán mới bằng mã cũ, giữ khả năng tra cứu hay thay đổi hiển thị là các quyết định khác nhau. Chỉ giải quyết phần được giao và có đủ căn cứ, không biến phát hiện mã trùng thành xóa lịch sử.

## 4. Từ kết luận mã trùng tới quy tắc giỏ, ưu đãi và giữ hàng

### 4.1. Gộp lựa chọn mua không đồng nghĩa gộp mọi dòng

Một khách có thể thêm A và B vào giỏ vì tưởng là hai mặt hàng khác. Sau khi đối chiếu, giao diện phải giúp khách biết đó là cùng bình lẻ, tránh mua nhầm lượng. Chính sách ví dụ cho phép hợp nhất dòng **chưa chốt** khi cùng chủ thể giỏ, mặt hàng, cấu hình, đơn vị bán và điều kiện tính tiền mới.

Nếu một dòng có nội dung khắc hoặc điều kiện đặc biệt khác, giữ riêng dòng dù cùng dùng phôi. Nếu đơn đã được chấp nhận, không sửa lịch sử thành “chỉ có một dòng” để che hai căn cứ giá hoặc hai yêu cầu mua độc lập.

Trước gộp cần trả lời: khách muốn tổng lượng cộng lại hay chỉ muốn một lựa chọn? Trong ví dụ đầu-cuối, khách xác nhận muốn giữ đủ **3 bình lẻ** từ A/B. Không tự suy rằng mua một lần ở mỗi mã là lỗi nhấn nút rồi giảm lượng của khách.

### 4.2. Đếm ưu đãi theo phạm vi chính sách

Nếu ưu đãi giới hạn mỗi mặt hàng, A/B phải cùng tham chiếu mặt hàng chuẩn khi xét giới hạn. Nhưng không tự phát minh quy tắc “một lần cho mọi biến thể” khi chính sách chỉ giới hạn theo dòng hoặc theo khách.

Bài dùng giảm 10% tiền hàng cho mọi dòng đủ điều kiện, không giới hạn lượt trên mỗi mặt hàng và không giảm phí giao. Việc A/B xuất hiện hai mã không tạo hai lớp giảm nối tiếp. Với tổng tiền hàng 600.000 đồng, giảm 10% là 60.000 đồng, không phải giảm thêm một lần vì hàng có hai bí danh.

Mỗi khoản giảm cần gắn với dòng đã chốt, phạm vi tính và số tiền được phân bổ. Sau đổi mã, không tính lại ưu đãi của giao dịch cũ bằng cấu hình hiện tại.

### 4.3. Giữ hàng theo tài nguyên, không theo số mã nhìn thấy

Trong bài, một bình lẻ cần 1 bình nguồn, một gói C cần 2 bình nguồn. Đặt 3 bình lẻ và 1 gói cần **5 bình**, dù giỏ ban đầu có ba dòng A/B/C hoặc sau đối chiếu chỉ còn hai dòng thương mại.

Một lần nhận yêu cầu giữ phải ghi rõ đang chuyển trạng thái của khoản giữ nào. Nếu yêu cầu dùng B được nhận diện thành A, không tạo thêm khoản giữ A sau khoản giữ B cho cùng ý định. Cũng không giải phóng giữ của đơn khác chỉ vì đơn đó vẫn ghi mã B.

Cùng mặt hàng ở hai kho không làm hai kho thành một vị trí. Cần giữ được phần phân bổ theo kho, nhưng không nhân số dòng tính ưu đãi hoặc quyền hoàn chỉ vì một dòng hàng được giao từ hai nơi.

### 4.4. Lịch sử và hậu mãi giữ căn cứ giao dịch gốc

Một đơn cũ `O-CU` đã mua 2 bình dưới mã B, giá 195.000 đồng/bình, giảm 10% tiền hàng, phí giao 20.000 đồng. Đơn đã thu **371.000 đồng** gồm 351.000 tiền hàng và 20.000 phí giao. Mỗi bình có tiền hàng thực trả **175.500 đồng**.

Nếu chính sách của đơn cũ cho trả một bình, không thu hồi ưu đãi còn lại và không hoàn phí giao của nhánh này, số hoàn là **175.500 đồng**. Không dùng giá mới 200.000, cũng không lấy mức 180.000 của một đơn mới sau đối chiếu. Mã B vẫn cần tra cứu được để nối tới đúng dòng, quy cách và khoản thu cũ.

Khi trả, lượng đang được dành cho yêu cầu trả/hoàn còn mở phải được tính cùng lịch sử đã hoàn. Đổi mã hoặc gửi yêu cầu mới bằng bí danh khác không tạo thêm quyền trả cùng một đơn vị hàng.

## 5. Ví dụ hoàn chỉnh: phát hiện A/B trùng rồi chốt và trả một phần

### 5.1. Chính sách và giỏ đầu vào

Ca này dùng đúng dữ kiện mục 2. Giá đã là giá khách phải trả trong phạm vi ví dụ, không có khoản cộng thêm ngoài phí giao nêu dưới đây.

- Khách chọn 1 bình qua A, 2 bình qua B và 1 gói hai bình qua C.
- Khách xác nhận muốn mua tổng 3 bình lẻ và 1 gói, không giảm lượng khi biết A/B là cùng hàng.
- Bản tính mới dùng giá 200.000 đồng/bình lẻ của Mộc và 360.000 đồng/gói C; giảm 10% tiền hàng sau chọn lượng; phí giao cố định 30.000 đồng cho ca này.
- Toàn giỏ được chấp nhận hoặc từ chối như một đơn vị; phải giữ đủ 5 bình trước khi khởi tạo thu. Chưa có khoản thu cho bản giỏ ban đầu.
- Khi trả được chấp nhận, không tính lại ưu đãi của hàng còn giữ. Phí giao không hoàn trong các nhánh trả một phần của bài.
- Gói C được phép trả từng bình thành phần theo chính sách giả định, mỗi bình nhận một nửa tiền hàng thực trả của gói. Không suy chính sách này cho mọi bộ sản phẩm.

### 5.2. Bản tiền trước và sau khi làm rõ mã

Bản giỏ cũ đang hiển thị nhưng **chưa được khách chấp nhận chốt**:

| Dòng | Lượng | Giá | Trước giảm | Giảm 10% | Tiền hàng sau giảm |
|---|---:|---:|---:|---:|---:|
| A | 1 bình | 200.000 | 200.000 | 20.000 | 180.000 |
| B | 2 bình | 195.000 | 390.000 | 39.000 | 351.000 |
| C | 1 gói hai bình | 360.000 | 360.000 | 36.000 | 324.000 |
| **Tổng** | | | **950.000** | **95.000** | **855.000** |

Cộng phí giao 30.000 đồng, bản cũ hiển thị **885.000 đồng**. Sau ánh xạ A/B, bản tính mới cần được trình lại cho khách:

| Dòng chuẩn của bản tính mới | Lượng bán | Tài nguyên cần giữ | Trước giảm | Giảm phân bổ | Tiền hàng thực trả |
|---|---:|---:|---:|---:|---:|
| L1: bình lẻ, nhận diện chính A; dấu lựa chọn gốc A/B được giữ | 3 bình | 3 bình | 600.000 | 60.000 | 540.000 |
| L2: gói C | 1 gói | 2 bình | 360.000 | 36.000 | 324.000 |
| **Tổng** | **3 bình lẻ và 1 gói** | **5 bình** | **960.000** | **96.000** | **864.000** |

Tổng phải trả mới là **894.000 đồng**, tăng **9.000 đồng** so với bản hiển thị cũ. Khách phải biết B là mã cũ của cùng mặt hàng và thấy số tiền mới trước khi đồng ý. Phát hiện mã trùng không cho phép âm thầm thu mức mới bằng sự đồng ý với mức cũ.

Nếu khách không chấp nhận, kết quả là sửa/dừng giỏ, không phải tạo một đơn đã mua 5 bình rồi tìm cách thu bù sau.

### 5.3. Phân bổ và nhật ký đầu-cuối

Phương án được chọn: L1 lấy 3 bình ở K-HN, L2 lấy 2 bình ở K-HCM. Phương án này hợp lệ với lượng khả dụng 4 và 3 ban đầu.

| Mốc | Kết quả cần quan sát được | Hàng | Tiền và cam kết |
|---|---|---|---|
| T1 | Hồ sơ kết luận A/B đã được chấp thuận dựa trên M1–M3 | Chưa giữ thêm | Chưa thu; F vẫn chưa được gộp |
| T2 | Khách xem lại bản tính mới và xác nhận 3 bình lẻ, 1 gói, 894.000 đồng | Chưa hứa hàng chỉ vì khách xem giỏ | Lưu đúng bản điều kiện được chấp nhận |
| T3 | Tiếp nhận mã yêu cầu `REQ-MOC-01`, giữ đủ theo định mức | K-HN giữ mới 3, K-HCM giữ mới 2; còn khả dụng tổng 2 | Chưa ghi đã thu |
| T4 | Chấp nhận đơn `O-MOC-01` với hai dòng thương mại | Dấu A/B của lựa chọn gốc nối về L1; không giữ lần nữa | Căn cứ tiền là bản mới, không phải giá B cũ |
| T5 | Gửi yêu cầu thu, sau đó có kết quả thu thành công | Giữ theo cùng đơn | Xác nhận đã thu 894.000 một lần; gửi lại không tạo khoản thu mới |
| T6 | Giao đủ hai phần theo kho | Giao 3 bình lẻ và gói gồm 2 bình; có bằng chứng phần lượng | Thu tiền không thay bằng chứng giao; giao xong không xóa lịch sử giữ |
| T7 | Khách yêu cầu trả 1 trong 3 bình lẻ của L1; điều kiện trả đã được chấp nhận | Dành đúng 1 bình của L1 cho yêu cầu trả; không đụng L2 | Quyền hoàn 180.000 đồng; chưa phải hoàn thành |
| T8 | Tiếp nhận hàng trả để kiểm tra, khởi tạo hoàn theo đúng nghĩa vụ | Bình về vùng cách ly, chưa tự tăng khả dụng | Trạng thái khoản hoàn là đang xử lý cho tới kết quả cuối |
| T9 | Có xác nhận hoàn thành khoản hoàn | L1 còn 2 bình khách giữ; L2 vẫn đủ 1 gói | Đã hoàn 180.000 một lần; thực chi còn 714.000 đồng |

Đối soát cuối về tiền: `894.000 − 180.000 = 714.000`, đồng thời `2 × 180.000 + 324.000 + 30.000 = 714.000`. Cách tính này giữ đúng phần tiền của gói và phí giao, không chia đôi mọi thành phần của đơn.

Đối soát nguồn hàng trước khi nhận bình trả: ban đầu có 9 bình vật lý, giao đi 5 còn 4; khoản giữ của đơn khác vẫn là 1 và cách ly cũ vẫn là 1, nên khả dụng còn 2. Khi nhận lại 1 bình vào cách ly, tồn vật lý tăng 1 và cách ly cũng tăng 1; khả dụng **chưa tự tăng**. Chỉ khi có quyết định kiểm tra đủ điều kiện bán lại thì mới chuyển phần tương ứng ra khỏi cách ly.

### 5.4. Những quyết định thiết kế cần bàn giao

1. **A/B tương đương về nhận diện, không tương đương mọi giá lịch sử.** B vẫn tra cứu được cho O-CU, trong khi giao dịch mới dùng bản tính được khách chấp nhận.
2. **Một nguồn tồn, nhiều cách gọi và quy cách bán.** L1 cần 3 bình, L2 cần 2 bình; không cộng “tồn A”, “tồn B” và “tồn gói” thành ba kho hàng.
3. **Đơn vị bán và đơn vị trả phải được nối bằng quy tắc.** Trả một bình lẻ dùng 180.000 đồng; trả một thành phần của gói ở nhánh riêng dùng 162.000 đồng, không tráo hai mức.
4. **Lưu dấu mã gốc phục vụ giải thích.** Người hỗ trợ tìm theo B phải thấy đúng dòng đã mua, không nhận kết quả “hàng không tồn tại” sau đổi mã.
5. **Chống trùng theo giao dịch và nghĩa vụ, không theo nhãn hiện tại.** Gửi lại yêu cầu bằng B sau lần đầu qua A không được tạo thêm tác động cho cùng ý định đã nhận diện hợp lệ.

### 5.5. Các nhánh ngoại lệ độc lập

| Nhánh độc lập | Kết quả cần có | Điều không được làm |
|---|---|---|
| Khách không đồng ý tổng mới 894.000 đồng | Giữ giỏ ở trạng thái cần quyết định hoặc dừng theo lựa chọn; chưa thu | Lấy bản cũ 885.000 làm chấp thuận cho mức mới |
| Giữ K-HCM thất bại, dù K-HN đã giữ 3 bình | Vì chính sách toàn giỏ, không chấp nhận thành công; xử lý nhả phần đã giữ theo đúng giao dịch | Giữ treo K-HN, hoặc tự xóa gói rồi báo đã mua phần còn lại |
| Kết quả thu chưa rõ do mất phản hồi | Theo dõi khoản thu gốc và trạng thái xác minh; chưa khẳng định thất bại hay thành công | Tạo thu mới chỉ vì người dùng quay lại bằng mã B |
| Khách gửi lại yêu cầu trả cùng 1 bình bằng một mã yêu cầu mới | Phát hiện phần lượng đã dành cho hồ sơ trả/hoàn đang mở; không cấp quyền vượt | Chỉ chống lặp theo mã yêu cầu mà bỏ qua phần lượng thực tế |
| Một bình thành phần của gói được trả và chấp nhận trong ca riêng | Hoàn 162.000; tổng thực chi ca này 732.000 = 540.000 + 162.000 + 30.000 | Cộng với nhánh đã trả 1 bình lẻ khi đề không nói chúng cùng xảy ra |

Các nhánh trong bảng không được cộng dồn vào kết quả chính. Khi cần kiểm thử nhiều sự kiện nối tiếp, phải dựng lại lịch sử phần lượng và tiền tại từng mốc.

## 6. Tiêu chí nghiệm thu cho hồ sơ phát hiện mã trùng

Các tiêu chí dưới đây dùng chính sách và dữ kiện giả định của bài. Mỗi kết quả phải có bằng chứng gắn đúng phạm vi, không chỉ một nhãn “đã gộp”.

### AC1 — Kết luận dựa trên cấu hình và bằng chứng

**Given** A/B khác tên và giá nhưng có M1, M2 chứng minh cùng cấu hình và quy cách trong Mộc, **When** người có quyền duyệt hồ sơ, **Then** kết luận là cùng mặt hàng với B là bí danh; phần chênh giá được ghi thành vấn đề điều kiện thương mại riêng, không làm mất lịch sử B.

### AC2 — Không dùng tên giống để gộp trường hợp thiếu dữ kiện

**Given** F có tên gần A nhưng chưa rõ nắp và màu chuẩn, **When** chạy lượt rà soát, **Then** F được giữ là ứng viên chưa đủ bằng chứng; không lấy tồn, ảnh hoặc quyền hoàn của A áp vào F.

### AC3 — Một nguồn tồn không bị cộng qua hai mã

**Given** A/B cùng đọc nguồn M3 với khả dụng 4 ở K-HN và 3 ở K-HCM, **When** tính lượng có thể nhận mới, **Then** kết quả là 7 bình. Khoản giữ cũ hiện ở cả A/B chỉ được tính theo một khoản giữ gốc đã xác minh.

### AC4 — Hai khách tranh đơn vị cuối qua hai bí danh

**Given** trong một ca riêng, nguồn chung còn đúng 1 bình khả dụng và chưa có giữ trước, hai khách gửi yêu cầu độc lập, một qua A, một qua B, mỗi khách mua 1 bình, **When** xử lý giữ, **Then** chỉ tối đa một yêu cầu được giữ và chấp nhận. Yêu cầu còn lại nhận kết quả không đáp ứng; không có nhánh cả hai thắng vì khác mã.

### AC5 — Gửi lại không tăng lượng giữ hoặc tiền thu

**Given** REQ-MOC-01 đã được tiếp nhận cho đúng khách và nội dung đã xác nhận, **When** cùng yêu cầu được gửi lại qua đường tra cứu dùng B, **Then** nối về kết quả/tiến độ ban đầu, không sinh thêm đơn, giữ thêm 5 bình hay thu thêm 894.000 đồng. Cùng mã nhưng khác nội dung phải được phát hiện xung đột theo thiết kế, không sửa ngầm đơn cũ.

### AC6 — Tính lại giỏ mới cần sự đồng ý phù hợp

**Given** bản giỏ chưa chốt hiển thị 885.000 và bản mới sau đối chiếu là 894.000 đồng, **When** khách tiếp tục, **Then** khách được biết thay đổi 9.000 đồng và xác nhận bản mới trước khi nhận cam kết mua. Không giữ đơn đã mua bằng một tổng không được chấp nhận.

### AC7 — Mã đổi không làm giá hoàn lịch sử đổi

**Given** O-CU đã mua B với giá thực trả mỗi bình 175.500 đồng, **When** một bình được chấp nhận trả theo chính sách ca cũ, **Then** số hoàn là 175.500, không phải 180.000 hoặc giá niêm yết 200.000. Lịch sử vẫn cho tra cứu đúng mã gốc và dòng đã mua.

### AC8 — Phần lượng đang xử lý hậu mãi chỉ được dành một lần

**Given** một bình của L1 đã thuộc yêu cầu trả được chấp nhận và hoàn đang xử lý 180.000 đồng, **When** yêu cầu khác lại đòi trả chính bình đó qua bí danh B, **Then** không cấp thêm quyền hoàn. Hai bình lẻ còn lại chỉ được xét theo lượng chưa trả/chưa dành cho hồ sơ mở; không chặn toàn dòng một cách máy móc.

## Lỗi thường gặp và cách sửa

| Cách làm sai | Hệ quả nghiệp vụ | Cách sửa cụ thể |
|---|---|---|
| Dùng tên gần giống hoặc cùng ảnh làm kết luận cuối | Gộp khác dung tích, phiên bản nắp hoặc tình trạng | So sánh đặc điểm quyết định cam kết và giữ hồ sơ chưa đủ dữ kiện |
| Coi cùng vật phẩm là cùng chào bán của mọi nhà bán | Lấy tồn và trách nhiệm của Nhà bán Hai bù cho Mộc | Tách nhận diện vật phẩm khỏi bên bán, nguồn hàng và điều kiện của dòng |
| Thấy hai mã có tồn 7 rồi báo còn 14 | Chấp nhận lượng không có thật | Đối chiếu nguồn vật lý, chứng từ và khoản giữ trước khi tổng hợp |
| Xóa một lô nhập thật vì cho rằng mọi dữ liệu dưới mã cũ là bản sao | Làm mất hàng thực và nghĩa vụ giao của đơn đang mở | Phân biệt mã trùng với bản ghi nguồn trùng; kiểm chứng từng quan hệ nguồn |
| Gộp gói hai bình thành một bình chỉ vì cùng model | Giữ thiếu 1 bình mỗi gói, hoàn sai quy cách | Giữ đơn vị bán và định mức C = 2 bình nguồn |
| Dùng giá mới của A để hoàn O-CU | Hoàn sai căn cứ đã chốt, lệch tiền của khách | Đọc giá, ưu đãi và chính sách trên dòng lịch sử |
| Gộp mọi dòng cùng mặt hàng sau khi đơn đã tạo | Mất cấu hình khắc, giá hoặc quyền lợi khác nhau | Giữ dòng và phần lượng có căn cứ khác; ánh xạ chỉ hỗ trợ nhận diện |
| Chống trùng chỉ theo mã yêu cầu hoàn, không theo phần lượng | Yêu cầu mới qua bí danh khác hoàn thêm cùng hàng | Tính lượng/tiền đã hoàn và đang dành cho hồ sơ mở, nối đúng nghĩa vụ gốc |
| Nhận hàng trả là tự cộng ngay vào khả dụng | Bán tiếp hàng lỗi hoặc chưa kiểm tra | Ghi nhận về kiểm tra/cách ly, chỉ mở bán lại khi điều kiện đạt |

## Bài thực hành

### Bài 1 — Phân loại cặp mã bằng bằng chứng

Một cửa hàng có bốn bản ghi cho bình T8:

| Mã | Dữ kiện được cung cấp |
|---|---|
| P | Nhà sản xuất A, T8, đỏ chuẩn R, 600 ml, nắp V2, mới, bán 1 bình |
| Q | Cùng nhà sản xuất, T8, `Red = R` theo bảng màu, 0,6 l, nắp V2, mới, bán 1 bình; có phiếu xác nhận Q là mã cũ của P |
| R | T8 đỏ, 600 ml, nắp V2, mới, gói ghép 3 bình lấy từ nguồn bình lẻ |
| S | T8 đỏ, 600 ml, không có thông tin phiên bản nắp; không có phiếu đổi mã |

Hãy lập bảng kết luận P/Q, P/R, P/S với ba cột: kết quả, bằng chứng còn cần hoặc đã đủ, tác động tới giữ hàng. Không suy nguồn tồn Q là bản sao chỉ từ phiếu đổi mã; dữ kiện bài này chưa cung cấp bằng chứng về các chứng từ tồn.

### Bài 2 — Đối chiếu tồn hiển thị qua hai mã

Mã U và V đã được xác nhận là hai bí danh của cùng mặt hàng. Có bằng chứng chúng cùng đọc đúng một tập nguồn: tồn vật lý 8 chiếc, trong đó giữ hợp lệ 1 chiếc và cách ly 2 chiếc; lượng giữ và lượng cách ly không chồng nhau. Cả hai màn hình hiển thị lượng khả dụng từ cùng công thức như bài học.

Hai yêu cầu độc lập mua 3 chiếc qua U và 3 chiếc qua V; chính sách không nhận thiếu lượng trong một yêu cầu và không bán vượt tồn. Chưa có yêu cầu nào giữ trước ca này. Hãy tính khả dụng, mô tả các nhánh kết quả nếu một yêu cầu giữ xong trước yêu cầu kia, và nêu kết quả khi yêu cầu thắng gửi lại. Không tự gán khách qua U luôn thắng.

### Bài 3 — Tính lại giỏ mới nhưng giữ giá đơn cũ

Giỏ chưa chốt có 2 chiếc qua mã chính, giá hiển thị 150.000 đồng/chiếc, và 1 chiếc qua mã cũ, giá hiển thị 145.000 đồng/chiếc. Hai mã đã được chứng minh cùng mặt hàng. Chính sách bản tính mới dùng 150.000 đồng/chiếc cho cả ba, giảm 10% tiền hàng, phí giao 25.000 đồng, không có khoản cộng thêm khác. Khách xác nhận giữ đủ lượng và chấp nhận bản mới; thanh toán thành công.

Trong ca mới, một chiếc được chấp nhận trả, không tính lại ưu đãi còn lại và không hoàn phí giao. Độc lập với ca này, một đơn trước đó mua đúng một chiếc bằng mã cũ 145.000 đồng, giảm 10%, đã chốt và thu đủ; phí giao của đơn cũ không hoàn trong nhánh trả chiếc đó.

Hãy tính tổng cũ đang hiển thị của giỏ, tổng mới, mức thay đổi cần xác nhận, số hoàn và thực chi còn lại của ca mới. Nêu số tiền hàng được hoàn cho chiếc của đơn cũ và hai tiêu chí để mã cũ không tạo quyền hoàn lặp.

### Bài 4 — Bàn giao bí danh và quy cách mới khi hai khoản hoàn lệch tiến độ

Một cửa hàng có U là mã chính và V là bí danh đã được xác minh của cùng bình mới 250 ml, bán lẻ từng bình. Có bằng chứng cả hai cùng đọc một nguồn với **6 bình khả dụng**, không có khoản giữ trước. H3 là gói ghép **3 bình** từ nguồn đó, không có tồn gói riêng. Giá bình lẻ 120.000 đồng, giá H3 300.000 đồng/gói; giảm 10% tiền hàng, phí giao 20.000 đồng. Không có khoản cộng thêm khác.

Khách xác nhận mua 1 bình qua U, 1 bình qua V và 1 gói H3. Quy tắc cho phép gom hai lựa chọn lẻ thành dòng L1 với lượng 2, còn gói là dòng L2. Giữ đủ hàng, thu tiền một lần và giao đủ. Chính sách đã chốt cho phép trả từng thành phần của gói; tiền hàng sau giảm của gói chia đều cho ba bình. Không tính lại ưu đãi còn lại và không hoàn phí giao trong ca này.

Sau giao, danh mục ngừng cho mua mới qua V và định nghĩa H3 mới thành gói 4 bình giá 380.000 đồng. Lịch sử L2 vẫn giữ đúng gói 3 bình đã mua. Tại mốc X, một bình thành phần của L2 đã được nhận về vùng kiểm tra, khoản hoàn R1 đã được duyệt và đang xử lý nhưng **chưa có xác nhận hoàn thành**. Một yêu cầu khác qua V đòi trả lại **chính phần lượng đã gắn với R1**, không phải bình thứ hai. Đồng thời, khách yêu cầu trả một bình lẻ khác thuộc L1; yêu cầu hợp lệ này được chấp nhận thành R2 nhưng chưa nhận hàng và chưa khởi tạo hoàn.

Hãy bàn giao: (a) bảng định danh, lượng bán và lượng nguồn của đơn; (b) bản tiền đã thu, quyền hoàn R1/R2, tiền thu ròng tại mốc X và tiền thu ròng nếu cả hai hoàn thành; (c) lượng còn có thể xét trả mới trên L1/L2 tại mốc X và kết quả yêu cầu chồng R1; (d) ba tiêu chí Given–When–Then cho đổi bí danh, quy cách gói và kết quả hoàn lặp. Không dùng gói 4 bình hiện tại để tính lại giao dịch cũ; không coi hàng về kiểm tra là hàng đã sẵn bán.

<details>
<summary>Gợi ý đối chiếu bốn bài thực hành</summary>

**Bài 1.** P/Q cùng mặt hàng theo cấu hình và phiếu đổi mã, Q có thể được nhận diện như bí danh trong phạm vi đã xác nhận. Tuy nhiên, cần đối chiếu chứng từ nhận, nguồn vật lý và khoản giữ trước khi kết luận cách tổng hợp tồn; không được tự bỏ nguồn dưới Q. P/R khác đơn vị bán: một bình so với gói ba bình, nên một đơn vị R cần 3 bình nguồn theo dữ kiện, không đổi thành 1. P/S chưa đủ bằng chứng vì thiếu phiên bản nắp và quan hệ đổi mã; giữ ứng viên để xác minh, chưa tự dùng tồn hoặc giao thay P cho S. Màu và dung tích đã giống không làm phần thiếu trở thành không quan trọng.

**Bài 2.** Khả dụng là `8 − 1 − 2 = 5 chiếc`, không phải 10 vì hai màn hình. Nếu U giữ 3 trước, còn 2 nên V không được chấp nhận đủ 3; nếu V giữ 3 trước thì ngược lại. Không có kết quả cả hai giữ đủ 3 vì tổng 6 vượt 5. Theo chính sách ca này, yêu cầu thua được báo không đáp ứng, không tự đổi xuống 2 chiếc. Gửi lại yêu cầu thắng với cùng phạm vi và nội dung nối về giao dịch đã có, không giữ thêm 3 hay tạo khoản thu mới. Việc yêu cầu thua được mua lại về sau phải là một ý định mới theo đúng điều kiện lúc đó, không biến bản gửi lại thành cơ hội giữ lần nữa không kiểm soát.

**Bài 3.** Bản hiển thị cũ có tiền hàng `2 × 150.000 + 145.000 = 445.000`, giảm 44.500, cộng phí giao 25.000 thành **425.500 đồng**. Bản mới có tiền hàng 450.000, giảm 45.000, cộng phí giao thành **430.000 đồng**, tăng **4.500 đồng** cần được khách chấp nhận. Mỗi chiếc mới thực trả 135.000; hoàn một chiếc là **135.000**, thực chi còn **295.000 đồng** = 270.000 tiền hai chiếc giữ lại + 25.000 phí giao. Chiếc của đơn cũ có tiền hàng thực trả và được hoàn **130.500 đồng** theo dữ kiện, không áp 135.000 của ca mới. Hai tiêu chí: (1) yêu cầu gửi lại qua mã cũ hoặc mã chính phải nối đúng dòng và nghĩa vụ đã có, không tăng tổng hoàn; (2) yêu cầu khác mã nhưng đòi cùng phần lượng đã dành cho hồ sơ trả/hoàn đang mở không được cấp thêm quyền, trong khi phần lượng còn hợp lệ vẫn được xét riêng.

**Bài 4.** Bản nhận diện và tiền của giao dịch cũ:

| Phạm vi | Lượng bán đã chốt | Bình nguồn phải giữ/giao | Tiền hàng trước giảm | Giảm phân bổ | Tiền hàng đã thu |
|---|---:|---:|---:|---:|---:|
| L1, mặt hàng chuẩn U, giữ dấu lựa chọn U/V | 2 bình lẻ | 2 | 240.000 | 24.000 | 216.000 |
| L2, H3 theo bản cấu thành cũ | 1 gói ba bình | 3 | 300.000 | 30.000 | 270.000 |
| **Tổng tiền hàng** | | **5** | **540.000** | **54.000** | **486.000** |

Cộng phí giao 20.000, **đã thu 506.000 đồng**. Giữ 5 bình từ nguồn chung 6 để lại 1 bình khả dụng, không phải trừ thêm theo V hoặc theo một “kho H3” tự tạo. Ngừng bí danh không xóa dấu V ở L1; định nghĩa H3 mới không biến lượng đã giao của L2 từ 3 thành 4.

| Khoản và mốc | Căn cứ và kết quả |
|---|---|
| R1, một thành phần L2 | Quyền hoàn `270.000 / 3 = 90.000 đồng`; đang xử lý, chưa cộng vào tiền đã hoàn thành |
| R2, một bình lẻ L1 | Quyền hoàn `216.000 / 2 = 108.000 đồng`; đã chấp nhận, chưa khởi tạo, vẫn là nghĩa vụ còn mở |
| Tại X | Đã hoàn thành 0; **tiền thu ròng 506.000 đồng**, không phải 308.000; tổng quyền hoàn đã được duyệt và còn mở là 198.000 đồng |
| Nếu chỉ R1 hoàn thành | Tiền thu ròng **416.000 đồng**; R2 còn mở 108.000, chưa được coi đã trả tiền cho khách |
| Nếu cả R1 và R2 hoàn thành đúng một lần | Đã hoàn 198.000; tiền thu ròng **308.000 đồng** = 108.000 của bình lẻ còn lại + 180.000 của hai bình trong gói còn lại + 20.000 phí giao |

Ở mốc X, L1 còn **1 bình** chưa trả/chưa được dành cho R2; L2 còn **2 bình thành phần** chưa trả/chưa được dành cho R1. Đây là lượng có thể được xét cho **yêu cầu mới đúng phần lượng**, không phải bảo đảm mọi yêu cầu sau đó đều đủ điều kiện. Yêu cầu qua V đòi lại phần đã thuộc R1 bị chặn cấp quyền lần hai, dù dùng mã yêu cầu mới. Không được lấy bình đó gắn lại thành bình lẻ để hưởng mức 108.000 đồng. Bình đã nhận về kiểm tra làm tăng lượng vật lý và lượng cách ly tương ứng, chưa tăng khả dụng; bình của R2 chưa được nhận nên không tăng lượng vật lý.

Ba tiêu chí mẫu:

1. **Given** U/V đã được ánh xạ và giao dịch gốc đã thu 506.000, **When** khách quay lại bằng V sau khi V bị ngừng mua mới, **Then** vẫn tra cứu đúng L1/L2 và tiến độ R1/R2 theo quyền truy cập; không tạo lại đơn, giữ nguồn hoặc thu tiền vì đường mã thay đổi.
2. **Given** L2 đã chốt H3 gồm 3 bình với tiền hàng 270.000 sau giảm, **When** danh mục H3 mới chuyển thành 4 bình, **Then** lịch sử giữ lượng 3, căn cứ hoàn 90.000 cho mỗi thành phần được phép trả; không áp giá 380.000 hoặc chia cho 4 lên L2.
3. **Given** R1 đã hoàn thành 90.000 và R2 vẫn chưa hoàn thành, **When** kết quả R1 đến lặp hoặc yêu cầu chồng cùng phần lượng qua V, **Then** tiền đã hoàn vẫn là 90.000 và tiền thu ròng 416.000; R2 vẫn là nghĩa vụ mở 108.000, không bị hoàn lại, đóng nhầm hoặc nhân đôi.

</details>

## Câu hỏi tự kiểm tra

1. Hai mã có cùng giá và cùng ảnh có đủ để kết luận cùng một mặt hàng bán được không? Cần kiểm tra nhóm đặc điểm nào trước?
2. Vì sao phiếu xác nhận đổi mã chưa đủ để kết luận mọi chứng từ tồn dưới mã cũ là bản sao phải bỏ?
3. Một gói hai bình dùng cùng nguồn với bình lẻ có phải là bí danh của một bình không? Quan hệ nào cần giữ khi chốt đơn và nhận trả?
4. Vì sao ánh xạ mã chính giúp tra cứu lịch sử nhưng không cho phép thay giá đã chốt bằng giá hiện hành?
5. Khi một khoản hoàn đang xử lý, tại sao chỉ khử trùng mã yêu cầu mới không đủ để bảo vệ quyền hoàn của đúng phần hàng?

<details>
<summary>Đáp án gợi ý cho năm câu hỏi tự kiểm tra</summary>

1. **Chưa đủ.** Ảnh hoặc giá giống chỉ giúp chọn ứng viên. Cần đối chiếu nhà sản xuất/model, cấu hình/phiên bản, tình trạng, đơn vị và quy cách bán, cùng phạm vi nhà bán và bằng chứng liên kết. Một khác biệt về số chiếc hoặc dung tích vẫn làm thay đổi cam kết dù hình giống nhau.
2. **Đổi cách gọi không chứng minh hàng vật lý bị nhân bản.** Hai nguồn có thể có những lần nhận thật khác nhau. Cần đối chiếu chứng từ, vị trí, nguồn vật lý và khoản giữ để phân biệt một góc nhìn được lặp lại với hai nguồn riêng hợp lệ; bỏ nhầm nguồn thật làm thiếu khả năng đáp ứng.
3. **Không.** Gói là đơn vị bán khác với định mức hai bình nguồn; bí danh của bình lẻ vẫn đại diện một bình. Phải giữ lượng thành phần và chính sách trả của gói, vì phân bổ tiền theo thành phần không tự cấp quyền tháo gói để trả trong mọi trường hợp.
4. **Nhận diện trả lời “đây là hàng nào”, không trả lời “khách đã đồng ý trả bao nhiêu”.** Dòng lịch sử giữ giá, ưu đãi, phí, cấu hình và chính sách tại điểm chốt. Ánh xạ hỗ trợ tìm đúng dòng đó; áp giá hôm nay có thể hoàn sai hoặc làm thay đổi giao dịch mà khách không chấp nhận.
5. **Cùng một phần hàng có thể bị đòi lại bằng mã yêu cầu hoặc bí danh khác.** Ngoài nhận diện lần gửi lại, phải dành lượng/tiền cho nghĩa vụ đã chấp nhận và đối chiếu phần đã hoàn lẫn đang xử lý. Đồng thời vẫn xét riêng phần còn đủ điều kiện, không khóa toàn dòng chỉ vì đã có một lần trả.

</details>

## Checklist nghiệm thu

- [ ] Mỗi kết luận trùng nêu rõ lớp nhận diện, nhà bán, đơn vị bán và phạm vi áp dụng.
- [ ] Cấu hình, phiên bản, tình trạng và quy cách được đối chiếu bằng bằng chứng, không chỉ tên hoặc ảnh.
- [ ] Có kết quả “chưa đủ dữ kiện” và phần cần xác minh, không tự gộp trường hợp thiếu căn cứ.
- [ ] Ánh xạ mã chính/bí danh giữ được dấu mã gốc và không xóa dòng giao dịch đã phát sinh.
- [ ] Nguồn vật lý, chứng từ và khoản giữ được đối chiếu trước khi cộng hoặc loại bản ghi tồn.
- [ ] Bình lẻ và gói dùng đúng định mức nguồn; không cộng thêm tồn giả cho bí danh hoặc gói ghép.
- [ ] Bản tính mới nêu rõ thay đổi tiền và cần sự xác nhận phù hợp trước khi chốt hoặc thu.
- [ ] Ca tranh đơn vị cuối qua hai bí danh chỉ cho tối đa lượng giữ trong nguồn thực tế.
- [ ] Gửi lại cùng giao dịch không tạo thêm đơn, giữ hàng hoặc khoản thu dù dùng đường tra cứu khác.
- [ ] Hậu mãi dùng đúng giá và quy cách đã chốt, tính cả lượng/tiền đang dành cho nghĩa vụ mở để không hoàn chồng.
- [ ] Hàng trả về kiểm tra và hoàn tiền hoàn thành được ghi nhận bằng chứng riêng, không tự tăng khả dụng hoặc báo đã hoàn sớm.

## 7. Ghi nhớ khi bàn giao kết quả thực hành

Một kết luận “A/B trùng” chỉ có giá trị khi nói rõ trùng ở lớp nào, trong phạm vi nào và dựa trên bằng chứng nào. Bộ bàn giao tối thiểu cần nối được từ nhận diện mặt hàng tới đơn vị bán, nguồn tồn, bản tính được khách chấp nhận và căn cứ hậu mãi của đúng dòng đã mua.

Không làm sạch bằng cách xóa bớt sự khác nhau đang có ý nghĩa. Giữ quy cách gói, chủ thể bán, cấu hình cá nhân hóa và giá lịch sử; chỉ thống nhất những gì đã được chứng minh tương đương. Thước đo thành công là không còn bán vượt tài nguyên, không thu hoặc hoàn lặp và vẫn giải thích được quyền lợi của giao dịch cũ sau khi mã hiện tại thay đổi.

## Tài liệu tham khảo

1. [Shopify Help Center — Using SKUs to manage inventory](https://help.shopify.com/en/manual/products/details/sku). Tra cứu định danh biến thể, nhận diện SKU trùng và dùng SKU qua nhiều vị trí; giúp đặt câu hỏi về đối tượng được nhận diện. Khuyến nghị của nền tảng không thay bằng chứng xác minh hai mã trong hồ sơ thực hành.
2. [Shopify Help Center — Eligibility and considerations for using product bundles](https://help.shopify.com/en/manual/products/bundles/eligibility-and-considerations). Tra cứu các dạng gói, quan hệ mã gói/thành phần, tồn và trả hàng; dùng để đối chiếu vì sao gói nhiều chiếc không đơn giản là tên khác của một chiếc. Điều kiện cụ thể vẫn phải được chốt theo mô hình thực tế.
3. [Shopify Help Center — Refunding orders](https://help.shopify.com/en/manual/fulfillment/managing-orders/refunding-orders). Tra cứu hoàn một phần, phí giao và lựa chọn nhập lại hàng; hỗ trợ tách kết quả tiền khỏi việc hàng đã trở lại nguồn có thể bán. Các con số và quyền trả thành phần trong bài là chính sách giả định, không phải mặc định của Shopify.
