# Xây dựng North Star Metric và các yếu tố đầu vào tạo giá trị

> **Trọng tâm bài học:** Xây dựng North Star Metric từ kết quả người dùng thực sự nhận được, rồi phân rã thành các đầu vào có định nghĩa và cùng tập dữ liệu. **Nguyên tắc cốt lõi:** Đẳng thức chỉ số không chứng minh quan hệ nhân quả; mọi cách tăng NSM phải được kiểm chứng cùng chất lượng dữ liệu, chỉ số bảo vệ và giá trị dài hạn.

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Phân biệt NSM, kết quả kinh doanh, chỉ số đầu vào, chẩn đoán và bảo vệ trong một sản phẩm cụ thể.
- Thiết kế hồ sơ NSM có đơn vị đếm, tập đối tượng, cửa sổ thời gian, nguồn dữ liệu và quy tắc chốt rõ ràng.
- Tính và kiểm tra cây `U × F × C × Q` bằng tử số, mẫu số và đơn vị tương thích.
- Xử lý dữ liệu trùng, dữ liệu chưa hoàn tất và mẫu số bằng 0 mà không làm đẹp báo cáo.
- Viết giả thuyết cải thiện một đầu vào cùng kế hoạch kiểm chứng và điều kiện bảo vệ.
- Đánh giá một phương án ưu tiên mà không nhầm tác động ước lượng với kết quả đã chứng minh.

## 1. Từ mục tiêu kinh doanh đến giá trị người dùng thực sự nhận được

Một nhóm sản phẩm có thể đồng thời tăng lượt cài đặt, lượt mở ứng dụng và số thông báo được nhấp, nhưng người dùng vẫn không giải quyết được việc họ cần làm. Những con số này phản ánh hoạt động; chúng chưa tự chứng minh giá trị sản phẩm.

**North Star Metric (NSM)** là chỉ số trung tâm biểu thị lượng hoặc phạm vi giá trị cốt lõi mà sản phẩm thực sự mang lại cho người dùng trong một khoảng thời gian. Nhóm dùng chỉ số này để thống nhất hướng phát triển, rồi phân rã thành các yếu tố đầu vào mà từng nhóm có thể tác động.

Một NSM hữu ích cần trả lời được ba câu hỏi:

1. Người dùng thuê sản phẩm làm việc gì cho họ?
2. Sự kiện hoặc trạng thái nào cho thấy họ đã nhận được kết quả đó, thay vì mới bắt đầu thao tác?
3. Khi kết quả ấy tăng lên một cách lành mạnh, tại sao điều đó có khả năng hỗ trợ chiến lược kinh doanh?

Mối liên hệ với kinh doanh là một **giả thuyết cần kiểm chứng**. Không được mặc định rằng NSM tăng thì doanh thu, lợi nhuận hoặc khả năng giữ chân chắc chắn tăng.

### Phân biệt các vai trò của chỉ số

| Loại chỉ số | Câu hỏi chính | Ví dụ ở sản phẩm giao bữa trưa |
|---|---|---|
| Kết quả kinh doanh | Doanh nghiệp có phát triển bền vững không? | Lợi nhuận đóng góp, doanh thu thuần |
| North Star Metric | Người dùng đã nhận bao nhiêu giá trị cốt lõi? | Số đơn bữa trưa được giao đạt cam kết |
| Đầu vào tạo giá trị | Yếu tố nào có thể làm lượng giá trị thay đổi? | Người đặt hàng, tần suất đặt, tỷ lệ giao thành công, tỷ lệ đạt chuẩn |
| Chỉ số chẩn đoán | Điểm nghẽn cụ thể nằm ở đâu? | Thời gian nhà hàng xác nhận, tỷ lệ lỗi thanh toán |
| Chỉ số bảo vệ | Tăng trưởng có đang gây tác dụng phụ không? | Khiếu nại, chi phí hỗ trợ, mức thu nhập của người giao hàng |

Doanh thu là kết quả quan trọng nhưng có thể tăng do tăng giá hoặc thay đổi cách ghi nhận mà không có thêm giá trị cho người dùng. Lượt đăng ký phản ánh khả năng thu hút nhưng thường nằm trước thời điểm nhận giá trị. Cả hai vẫn cần được theo dõi, chỉ là không tự động trở thành lựa chọn tốt nhất cho NSM.

NSM cũng không thay thế toàn bộ hệ thống đo lường. Có một chỉ số trung tâm không có nghĩa chỉ cần nhìn một con số. Cách kết nối NSM với các đầu vào được trình bày trong [North Star Framework của Amplitude](https://www.amplitude.com/books/north-star/about-north-star-framework).

## 2. Chọn một ứng viên North Star Metric có ý nghĩa

### 2.1. Viết rõ lời hứa giá trị trước khi chọn số

Bắt đầu bằng một câu có đối tượng, nhu cầu và kết quả:

> Với nhân viên văn phòng có giờ nghỉ trưa cố định, sản phẩm giúp họ nhận đúng bữa ăn đã đặt trong khoảng thời gian đã hứa, giảm công sức tự tổ chức bữa trưa.

Từ đó, lập chuỗi:

```mermaid
flowchart TD
    A["Nhu cầu: bữa trưa đúng giờ, đúng món"] --> B["Hành vi: tìm món, đặt hàng, thanh toán"]
    B --> C["Kết quả nhận được: đơn giao đạt cam kết"]
    C --> D["Đo NSM: số đơn đạt cam kết mỗi tuần"]
    C -. "Giả thuyết cần kiểm chứng" .-> E["Giá trị lặp lại: tin cậy cho những bữa sau"]
    E -. "Giả thuyết cần kiểm chứng" .-> F["Giữ chân và kinh tế đơn hàng tốt hơn"]
    G["Kiểm tra chất lượng, chi phí và an toàn"] --> D
    G --> F
```

Hai mũi tên nét đứt là quan hệ cần có bằng chứng, không phải đẳng thức. Người dùng có thể hài lòng nhưng không quay lại vì thay đổi nơi làm việc; họ cũng có thể quay lại chỉ vì khuyến mại lớn.

### 2.2. Đánh giá các ứng viên thay vì chọn chỉ số dễ lấy nhất

| Tiêu chí | Câu hỏi kiểm tra |
|---|---|
| Gần giá trị người dùng | Con số phản ánh kết quả đã nhận hay chỉ sự chú ý và thao tác? |
| Phù hợp chiến lược | Nó có khuyến khích đúng nhóm khách hàng, tình huống sử dụng và định vị? |
| Có thể tác động | Nhóm có thể nêu các đòn bẩy sản phẩm cụ thể, thay vì chỉ chờ thị trường? |
| Đo được nhất quán | Có định nghĩa, nguồn dữ liệu, đơn vị và thời gian rõ ràng không? |
| Có nhịp phản hồi phù hợp | Có đủ sớm để học và điều chỉnh mà không bóp méo chu kỳ sử dụng tự nhiên? |
| Khó tăng bằng cách gây hại | Nếu đội ngũ chỉ chăm tăng số này, điều gì có thể bị hy sinh? |
| Có khả năng liên hệ với sức khỏe dài hạn | Có kế hoạch kiểm tra quan hệ với giữ chân, tin cậy và kinh tế sản phẩm không? |

Không nhất thiết chấm điểm rồi lấy tổng cao nhất. Một ứng viên rất dễ đo nhưng gần như không liên quan đến giá trị không nên thắng nhờ các tiêu chí còn lại. Có thể đặt điều kiện loại trước, chẳng hạn phải đo được kết quả sử dụng và phải có khả năng kiểm tra chất lượng.

### 2.3. So sánh ứng viên trong một tình huống giả định

Xét **BữaTrưa**, một nền tảng giao bữa trưa cho nhân viên văn phòng. Toàn bộ tên, dữ liệu và quy ước của tình huống trong bài đều là giả định phục vụ học tập.

| Ứng viên | Lợi ích | Rủi ro khi dùng làm NSM |
|---|---|---|
| Số lượt mở ứng dụng mỗi tuần | Sớm, dễ quan sát | Khuyến khích tạo thêm lần mở; người dùng có thể mở nhiều vì theo dõi đơn bị trễ |
| Số đơn được đặt mỗi tuần | Gắn với ý định mua | Bao gồm đơn bị hủy, thất bại hoặc giao kém chất lượng |
| Tổng giá trị đơn hàng | Gần quy mô giao dịch | Bị ảnh hưởng bởi giá, giỏ hàng và khuyến mại; không thể hiện giao hàng đúng cam kết |
| Số đơn giao đạt cam kết mỗi tuần | Gần kết quả người dùng cần | Cần dữ liệu chất lượng; vẫn có thể tăng nhờ trợ giá không bền vững |

BữaTrưa chọn ứng viên cuối cho giai đoạn ưu tiên sự tin cậy của dịch vụ. Đây là lựa chọn theo chiến lược và lời hứa giá trị của tình huống, không phải công thức áp dụng cho mọi sản phẩm giao hàng.

## 3. Biến tên chỉ số thành một định nghĩa có thể tính lại

Cụm từ “giao đạt cam kết” chưa đủ để hai người độc lập tính ra cùng kết quả. Cần một bản đặc tả chỉ số.

### 3.1. Đặc tả NSM của BữaTrưa

**Tên đầy đủ:** Số đơn bữa trưa có ngày phục vụ trong tuần được giao đạt cam kết.

**Đơn vị:** đơn hàng duy nhất. Một đơn có nhiều suất ăn vẫn chỉ tính một đơn; không đổi ngầm sang đơn vị “suất ăn”.

**Đối tượng:** đơn thật của khách hàng trong phạm vi dịch vụ đang đo. Loại đơn thử nghiệm, đơn nội bộ và đơn gian lận đã được xác minh theo quy tắc được công bố; không tự loại các đơn có kết quả xấu.

**Tuần báo cáo:** từ 00:00 thứ Hai đến trước 00:00 thứ Hai kế tiếp, theo múi giờ Asia/Ho_Chi_Minh.

**Cách gán tuần:** dùng ngày phục vụ đã được ghi nhận khi đơn được xác nhận. Đơn đặt trước thuộc tuần cần phục vụ, không nhất thiết thuộc tuần tạo đơn. Lưu cả lịch sử thay đổi lịch phục vụ; không cho phép chuyển ngày hồi tố để đẩy đơn thất bại sang tuần khác.

**Một đơn đạt cam kết khi thỏa mãn đồng thời:**

- Có xác nhận đã giao thực tế.
- Giao trong khung giờ đã hứa được chốt theo chính sách của dịch vụ.
- Có xác nhận giao đủ các mục hàng theo quy trình kiểm tra hiện hành.
- Không bị hoàn tiền toàn bộ vì lỗi dịch vụ trong vòng 48 giờ sau thời điểm giao.

Các điều kiện này là quy ước minh họa. Một sản phẩm thực tế phải xác định nguồn chứng cứ và các ngoại lệ phù hợp với hoạt động của mình.

**Thời điểm chốt:** chờ hết kỳ phục vụ và cửa sổ theo dõi 48 giờ của các đơn đã giao trong kỳ, đồng thời đối soát các đơn chưa có trạng thái cuối. Báo cáo trước đó được ghi là tạm tính. Đơn còn treo không được mặc định là thành công; nếu chưa đối soát được, báo cáo phải tiếp tục nêu rõ phần chưa hoàn tất.

**Khiếu nại hoặc hoàn tiền muộn:** theo dõi riêng và có quy tắc điều chỉnh số liệu đã chốt. Không âm thầm sửa lịch sử mà không lưu vết.

### 3.2. Tại sao từng chi tiết lại quan trọng?

- **Định danh duy nhất:** một sự kiện giao hàng được gửi lại nhiều lần vẫn chỉ tạo một đơn trong phép đếm.
- **Ngày phục vụ:** giữ nhất quán giữa đơn đặt, đơn giao và đơn đạt chuẩn trong cùng một tập so sánh.
- **Cam kết ban đầu:** tránh làm đẹp số bằng cách kéo dài thời gian hứa sau khi đơn đã trễ.
- **Đơn bị hủy:** không thuộc tử số NSM nhưng vẫn phải xuất hiện trong tập đơn đầu vào và chỉ số hủy.
- **Trạng thái tạm tính:** tránh so tuần đã đủ dữ liệu với tuần mới qua một ngày.
- **Dữ liệu thiếu:** thiếu bằng chứng giao đủ không đồng nghĩa đã giao đủ. Phải công bố tỷ lệ thiếu và cách xử lý.

Một NSM có điều kiện chất lượng vẫn chỉ là đại diện cho giá trị. Chẳng hạn, người dùng có thể không khiếu nại dù món ăn không ngon. Vì vậy cần đối chiếu bằng phản hồi khách hàng và kiểm tra chất lượng, không xem dữ liệu vận hành là sự thật hoàn hảo về trải nghiệm.

### 3.3. Hồ sơ tối thiểu của một chỉ số

Mỗi chỉ số nên có tên, mục đích, công thức, đơn vị, đối tượng đủ điều kiện, quy tắc loại trừ, cửa sổ thời gian, nguồn dữ liệu, độ trễ, chủ sở hữu và phiên bản định nghĩa. Với tỷ lệ, ghi riêng tử số và mẫu số. Với chỉ số có mục tiêu, ghi cả cơ sở đặt mục tiêu và các điều kiện bảo vệ.

Hồ sơ này giúp nhóm sản phẩm, phân tích dữ liệu và vận hành tranh luận về cùng một đại lượng thay vì dùng ba con số cùng tên.

## 4. Phân rã NSM thành các yếu tố đầu vào tạo giá trị

### 4.1. Cây chỉ số bắt đầu từ một đẳng thức có nghĩa

Với mỗi tuần phục vụ đã xác định, gọi:

- `U`: số khách hàng duy nhất có ít nhất một đơn hợp lệ thuộc tuần đó.
- `O`: tổng số đơn hợp lệ thuộc tuần đó, bao gồm đơn bị hủy hoặc giao thất bại.
- `D`: số đơn trong `O` đã giao thực tế.
- `G`: số đơn trong `D` đạt đầy đủ các điều kiện cam kết.

Khi các mẫu số khác 0:

```text
F = O / U        Tần suất đặt đơn trên một khách hàng
C = D / O        Tỷ lệ giao thành công
Q = G / D        Tỷ lệ đạt cam kết trong các đơn đã giao

NSM = G = U × F × C × Q
```

Kiểm tra đơn vị:

```text
khách hàng
× đơn / khách hàng
× đơn giao / đơn
× đơn đạt cam kết / đơn giao
= đơn đạt cam kết
```

Tất cả biến phải thuộc **cùng tập đơn theo tuần phục vụ**. Lấy người đặt hàng trong tuần này nhưng tỷ lệ giao của một tập đơn theo ngày tạo khác sẽ làm mất ý nghĩa đẳng thức.

Nếu không có đơn hoặc không có đơn đã giao, tỷ lệ tương ứng là chưa xác định. NSM vẫn bằng số đếm `G`, thường là 0 trong trường hợp này. Không gán tùy tiện tỷ lệ bằng 100% chỉ để công thức chạy được.

### 4.2. Từ cây số học đến cây cơ hội sản phẩm

```text
Số đơn giao đạt cam kết
├── U: Khách hàng có đặt đơn
│   ├── Khách mới đến được lần đặt hợp lệ đầu tiên
│   └── Khách cũ tiếp tục đặt trong tuần
├── F: Số đơn trên mỗi khách đặt
│   ├── Phù hợp nhu cầu ăn trưa lặp lại
│   └── Thuận tiện khi đặt lại
├── C: Tỷ lệ giao thành công
│   ├── Nhà hàng có khả năng nhận và chuẩn bị đơn
│   ├── Có người nhận giao
│   └── Ít hủy hoặc lỗi xử lý
└── Q: Tỷ lệ đạt cam kết trong đơn đã giao
    ├── Giao trong khung giờ hứa
    ├── Giao đủ món
    └── Ít sự cố nghiêm trọng dẫn đến hoàn tiền toàn bộ
```

Tầng `U × F × C × Q` là phân rã số học chính xác theo định nghĩa. Các nhánh bên dưới là gợi ý nguyên nhân và cơ hội tác động, chưa phải quan hệ nhân quả đã được chứng minh.

Ba điều không nên làm:

1. **Nhầm hạng mục dự án với chỉ số đầu vào.** “Làm lại màn hình đặt món” là sáng kiến; “tỷ lệ hoàn tất đặt đơn hợp lệ” mới là chỉ số có thể quan sát.
2. **Nhân các tỷ lệ không tương thích.** Tỷ lệ đủ món và tỷ lệ đúng giờ có thể phụ thuộc nhau. Không nhân hai tỷ lệ biên rồi coi đó là tỷ lệ đồng thời đạt cả hai. Hãy đếm giao của các điều kiện hoặc dùng xác suất có điều kiện với mẫu số rõ ràng.
3. **Cộng các nhóm người bị chồng lấn.** Nếu chia `U` thành người mới và người quay lại, phải có quy tắc phân nhóm loại trừ nhau trong tuần. Người mới đặt hai lần vẫn là một khách mới, không được tính thêm vào nhóm quay lại chỉ vì có lần đặt thứ hai.

### 4.3. Đầu vào dẫn dắt và kết quả phụ thuộc cấp độ nhìn

So với NSM, tỷ lệ nhà hàng xác nhận đơn sớm có thể là chỉ báo dẫn dắt. Với nhóm cải thiện giao diện nhà hàng, tỷ lệ xác nhận lại là kết quả của những thay đổi họ làm.

Vì vậy, không có danh sách cố định rằng chỉ số nào luôn là “đầu vào” hoặc “đầu ra”. Phải chỉ rõ: đầu vào của kết quả nào, trong khoảng thời gian nào, thông qua cơ chế nào.

Một chỉ số đầu vào tốt thường có người chịu trách nhiệm, phản hồi đủ nhanh, gắn với một hành vi có thể tác động và không dễ tăng bằng cách làm hại phần còn lại của hệ thống.

## 5. Đọc số liệu và chọn điểm tác động

### 5.1. Tính đường cơ sở

Trong một tuần giả định đã chốt dữ liệu, BữaTrưa có:

| Đại lượng | Giá trị |
|---|---:|
| Khách đặt đơn hợp lệ `U` | 1.000 khách |
| Đơn hợp lệ `O` | 2.000 đơn |
| Đơn giao thực tế `D` | 1.800 đơn |
| Đơn giao đạt cam kết `G` | 1.440 đơn |

Suy ra:

```text
F = 2.000 / 1.000 = 2 đơn/khách
C = 1.800 / 2.000 = 90%
Q = 1.440 / 1.800 = 80%

NSM = 1.000 × 2 × 0,90 × 0,80 = 1.440 đơn
```

Nếu chỉ báo cáo 1.800 đơn giao thực tế, nhóm bỏ sót 360 đơn giao nhưng không đạt cam kết. Nếu chỉ nhìn 2.000 đơn được đặt, nhóm còn bỏ sót thêm 200 đơn không giao thành công.

### 5.2. Thêm người dùng không bảo đảm thêm giá trị

Một kịch bản mở rộng giả định có `U = 1.200`, `F = 2`, nhưng tải tăng khiến `C = 80%` và `Q = 70%`:

```text
NSM = 1.200 × 2 × 0,80 × 0,70 = 1.344 đơn
```

Số khách đặt tăng 20%, nhưng số đơn đạt cam kết giảm 96 đơn, tương đương khoảng 6,7% so với đường cơ sở. Kịch bản cho thấy vì sao cần nhìn cả hệ thống, không chỉ giao một mục tiêu thu hút khách cho nhóm tăng trưởng.

Đây là phép tính tình huống. Để kết luận một chiến dịch thực tế gây suy giảm, còn phải xét khác biệt nhu cầu, khu vực, ngày lễ, năng lực cung ứng và chất lượng dữ liệu.

### 5.3. Ước lượng tác động của từng đòn bẩy

Giữ các yếu tố khác bằng đường cơ sở:

- Tăng `C` từ 90% lên 95% cho `1.000 × 2 × 0,95 × 0,80 = 1.520` đơn, tăng 80 đơn.
- Tăng `Q` từ 80% lên 90% cho `1.000 × 2 × 0,90 × 0,90 = 1.620` đơn, tăng 180 đơn.

Mức tăng của `C` là **5 điểm phần trăm**, không phải tăng tương đối 5%. Mức tăng của `Q` là 10 điểm phần trăm.

Hai ước lượng không đủ để kết luận nên ưu tiên `Q`. Còn cần chi phí, độ tin cậy của giả thuyết, thời gian tạo tác động, giới hạn năng lực và tác dụng phụ. Cải thiện 10 điểm phần trăm chất lượng có thể khó hơn rất nhiều so với cải thiện 5 điểm phần trăm giao thành công.

Nếu cả `C` và `Q` cùng tăng đến các mức trên, kết quả là `1.710` đơn. Không cộng máy móc hai mức tăng riêng thành 260 đơn: các yếu tố được nhân với nhau nên có phần tác động kết hợp.

### 5.4. Phân đoạn để tránh số tổng che khuất vấn đề

Đọc NSM và các đầu vào theo khu vực, nhóm khách mới/cũ, loại nhà hàng và khung giờ khi các phân đoạn này có ý nghĩa với quyết định. Một tỷ lệ tổng có thể tăng chỉ vì tỷ trọng chuyển sang khu vực dễ phục vụ hơn, dù chất lượng trong từng khu vực không cải thiện.

Với tỷ lệ tổng, cộng tử số và mẫu số rồi chia. Ví dụ, nhà hàng A có 9/10 đơn giao đạt chuẩn, nhà hàng B có 50/100 đơn đạt chuẩn. Tỷ lệ chung là `59/110 ≈ 53,6%`, không phải trung bình đơn giản `(90% + 50%)/2 = 70%`.

Phải phân biệt mức tuyệt đối và tỷ lệ: một phân đoạn nhỏ có tỷ lệ lỗi cao chưa chắc là nơi tạo nhiều đơn lỗi nhất. Chọn điểm can thiệp theo cả quy mô ảnh hưởng, mức độ tổn hại và khả năng cải thiện.

## 6. Kiểm chứng giả thuyết và chống tối ưu lệch

### 6.1. Phân rã số học không chứng minh nguyên nhân

Từ đẳng thức, nếu `U`, `F`, `C` giữ nguyên thì `Q` tăng sẽ làm NSM tăng. Nhưng một tính năng cụ thể có thực sự tăng `Q` hay không là câu hỏi khác.

Ví dụ giả thuyết:

> Nếu nhà hàng nhận được danh sách kiểm món rõ ràng trước khi bàn giao, tỷ lệ thiếu món sẽ giảm, từ đó tăng tỷ lệ đơn đạt cam kết mà không kéo dài thời gian chuẩn bị quá mức.

Nhóm cần ghi trước:

- Đối tượng được thử nghiệm và đơn vị phân nhóm.
- Chỉ số trực tiếp: tỷ lệ thiếu món với mẫu số xác định.
- Chỉ số gần giá trị: `Q` và NSM của tập đơn đủ thời gian quan sát.
- Chỉ số bảo vệ: thời gian chuẩn bị, tỷ lệ giao trễ, khối lượng thao tác của nhà hàng.
- Thời gian thu thập, thời điểm chốt và tiêu chí ra quyết định dựa trên dữ liệu đường cơ sở.

Thử nghiệm theo nhà hàng có thể phù hợp hơn theo từng đơn nếu nhân viên dễ áp dụng cách làm mới cho mọi đơn. Tuy vậy, các nhà hàng vẫn có thể dùng chung đội giao và chịu chung tải. Cần xét ảnh hưởng chéo khi thiết kế và diễn giải thử nghiệm, thay vì mặc định hai nhóm hoàn toàn độc lập.

Nếu chỉ có dữ liệu trước và sau, phải nêu hạn chế quy kết nguyên nhân. Không gọi một biến là “đòn bẩy đã được chứng minh” chỉ vì nó đồng biến với NSM.

### 6.2. Gắn NSM với chỉ số bảo vệ cụ thể

| Cách làm tăng số trung tâm nhưng có thể gây hại | Chỉ số hoặc kiểm tra cần bổ sung |
|---|---|
| Trợ giá lớn để tăng khách và tần suất | Lợi nhuận đóng góp trên đơn, mức phụ thuộc khuyến mại |
| Kéo rộng khung giờ hứa để tăng tỷ lệ đúng hẹn | Độ dài thời gian hứa, tỷ lệ bỏ đặt, mức hài lòng về thời gian |
| Làm quy trình khiếu nại khó hơn để giảm hoàn tiền | Tỷ lệ liên hệ hỗ trợ thành công, thời gian xử lý, khảo sát độc lập |
| Tách một đơn thành nhiều đơn để tăng số đếm | Quy tắc nhận diện đơn gốc, chi phí và trải nghiệm trên mỗi nhu cầu đặt |
| Đẩy áp lực sang người giao hàng | Thu nhập sau chi phí, giờ làm, phản hồi và chỉ dấu an toàn phù hợp |
| Chỉ phục vụ các khu vực dễ để làm đẹp tỷ lệ | Phạm vi phục vụ, giá trị theo phân khúc chiến lược, lý do từ chối đơn |

Một hệ chỉ số thử nghiệm cần quan sát cả mục tiêu, tác dụng phụ và độ tin cậy dữ liệu, như phân loại của [Microsoft Experimentation Platform](https://www.microsoft.com/en-us/research/articles/patterns-of-trustworthy-experimentation-during-experiment-stage/). Ngưỡng bảo vệ phải được thống nhất trước khi đánh giá sáng kiến. Không đợi đến khi NSM tăng mới chọn một ngưỡng dễ vượt qua.

Chỉ số chất lượng nằm trong NSM cũng chưa thay thế các hàng rào này. Chẳng hạn, đơn không bị hoàn tiền toàn bộ vẫn có thể bị hoàn một phần, có khiếu nại chưa xử lý hoặc khiến người dùng không muốn quay lại.

### 6.3. Kiểm tra mối liên hệ với giá trị dài hạn

Theo dõi nhóm khách đã nhận đơn đạt cam kết và hành vi quay lại của họ trong cửa sổ phù hợp với nhịp ăn trưa. Đồng thời xem mức trợ giá, khu vực, lịch làm việc và lịch sử sử dụng để tránh diễn giải sai.

Nếu nhóm có nhiều đơn đạt chuẩn cũng quay lại nhiều hơn, đó là bằng chứng liên hệ hữu ích. Chưa thể kết luận mọi cách tăng đơn đạt chuẩn sẽ làm tăng giữ chân. Cần kết hợp nghiên cứu người dùng, dữ liệu theo nhóm và kết quả các can thiệp.

Nếu NSM tăng kéo dài nhưng khách không thấy dịch vụ đáng tin hơn, giữ chân giảm và kinh tế đơn hàng xấu đi, phải xem lại cả định nghĩa giá trị lẫn chiến lược, không chỉ thúc đội ngũ tăng chỉ số mạnh hơn.

## 7. Dùng NSM trong ưu tiên, lộ trình và vận hành nhóm

### 7.1. Nối một sáng kiến với chuỗi tác động

Một đề xuất ưu tiên nên thể hiện rõ:

```text
Vấn đề: khách nhận thiếu món trong giờ cao điểm
→ Cơ hội: giảm lỗi kiểm món trước bàn giao
→ Giải pháp dự kiến: danh sách kiểm món có xác nhận
→ Đầu vào kỳ vọng: tỷ lệ giao đủ tăng
→ Thành phần NSM: Q tăng
→ Giá trị kỳ vọng: thêm đơn giao đạt cam kết
→ Điều kiện bảo vệ: không tăng trễ giờ và gánh nặng thao tác quá mức
```

Cách nối này buộc nhóm giải thích vì sao tính năng xứng đáng có mặt trong lộ trình. Nó không ép mọi sáng kiến phải có tác động tức thời tới NSM. Công việc bảo mật, độ tin cậy, dữ liệu và tuân thủ có thể là điều kiện bắt buộc hoặc ngăn ngừa rủi ro; cần mô tả đúng vai trò thay vì gán một mức tăng NSM thiếu căn cứ.

### 7.2. Tách chỉ số, mục tiêu và kết quả cần đạt

- **Chỉ số:** số đơn giao đạt cam kết mỗi tuần.
- **Đường cơ sở giả định:** 1.440 đơn ở tuần quan sát đã chốt.
- **Mục tiêu minh họa:** tăng lên 1.620 đơn trong một khoảng thời gian được chọn.
- **Điều kiện chấp nhận:** đáp ứng các ngưỡng chất lượng, kinh tế và an toàn đã thống nhất.

Con số mục tiêu không phải một phần cố định của định nghĩa NSM. Muốn đặt mục tiêu thực tế phải xét xu hướng nhiều kỳ, mùa vụ, năng lực cung ứng và các giả thuyết có thể triển khai. Không dùng một tuần đơn lẻ làm bằng chứng rằng mức tăng sẽ bền vững.

### 7.3. Xác định trách nhiệm và nhịp xem xét

- Nhóm sản phẩm giữ rõ lời hứa giá trị và các giả thuyết ưu tiên.
- Nhóm dữ liệu giữ định nghĩa, nguồn tính và kiểm tra tính nhất quán.
- Nhóm vận hành xác minh chất lượng thực tế và những trường hợp dữ liệu bỏ sót.
- Các nhóm phụ trách đầu vào cùng chịu trách nhiệm với kết quả toàn hệ thống, không chỉ tối ưu phần được giao.

Việc gắn chủ sở hữu cho từng chỉ số trong cây cũng được nhấn mạnh trong [hướng dẫn NSM của Mixpanel](https://mixpanel.com/blog/north-star-metric/). Nhịp xem xét nên phù hợp độ trễ. Có thể theo dõi chỉ báo sớm hằng ngày và bàn về NSM đã chốt theo tuần. Khi xem bảng số, luôn hiển thị kỳ dữ liệu, mức hoàn tất và phiên bản định nghĩa.

### 7.4. Khi nào nên sửa hoặc thay NSM?

Xem lại NSM khi phân khúc trọng tâm hoặc lời hứa giá trị thay đổi, khi sản phẩm mở rộng sang một mô hình giá trị khác, hoặc khi bằng chứng cho thấy chỉ số đang tách rời trải nghiệm thực tế.

Không đổi chỉ số chỉ vì nhóm không đạt mục tiêu. Khi thay đổi thật sự cần thiết:

1. Ghi lý do và khác biệt của định nghĩa mới.
2. Tính lại lịch sử nếu dữ liệu cho phép; nếu không, ghi rõ điểm đứt gãy.
3. Chạy song song hai phiên bản trong giai đoạn phù hợp.
4. Cập nhật cây đầu vào, chủ sở hữu và các báo cáo liên quan.

Một sản phẩm có nhiều mô hình sử dụng độc lập có thể cần các chỉ số giá trị theo dòng sản phẩm. Đừng ghép các đơn vị không đồng nhất thành một tổng tùy ý chỉ để có đúng một con số. Trên nền tảng nhiều phía, NSM phía khách hàng cũng phải đi cùng sức khỏe nhà hàng và người giao hàng.

## Sản phẩm mẫu: hồ sơ NSM hoàn chỉnh của BữaTrưa

### Bối cảnh và đầu vào

Nhóm BữaTrưa muốn tăng độ tin cậy của dịch vụ trước khi mở rộng thu hút khách. Dùng tuần đường cơ sở ở mục 5.1: 1.000 khách, 2.000 đơn hợp lệ, 1.800 đơn đã giao và 1.440 đơn đạt cam kết. Giả định tập đơn đã đối soát, không thiếu bằng chứng chất lượng và cửa sổ hoàn tiền 48 giờ của mọi đơn đã giao đều kết thúc. Đây là tình huống tổng hợp giả định, không phải số liệu của doanh nghiệp thật.

Nhóm đi từ lời hứa giá trị, so sánh bốn ứng viên ở mục 2.3, chọn chỉ số kết quả giao hàng, rồi bàn giao hồ sơ sau cho sản phẩm, dữ liệu và vận hành.

### Đầu ra 1: bản đặc tả và phiếu kết quả đã điền

| Trường | Nội dung được thống nhất trong tình huống |
|---|---|
| Mã và phiên bản | `nsm-buatrua-v1`; chỉ đổi phiên bản khi thay đổi định nghĩa |
| Lời hứa giá trị | Nhân viên văn phòng nhận đủ bữa trưa trong khung giờ đã hứa |
| NSM và đơn vị | Số đơn bữa trưa giao đạt cam kết trong tuần phục vụ; đơn hàng duy nhất |
| Tập đơn | Đơn thật thuộc phạm vi dịch vụ đo lường; loại đơn thử nghiệm, nội bộ và gian lận đã xác minh; giữ đơn hủy trong `O` |
| Khóa đếm | `order_id` cho đơn, `customer_id` cho khách; gộp sự kiện gửi lại trước khi tính |
| Quy tắc đạt | Đã giao, trong khung giờ hứa đã chốt, đủ món có bằng chứng, không hoàn toàn bộ vì lỗi dịch vụ trong 48 giờ |
| Cửa sổ | Tuần thứ Hai đến trước thứ Hai kế tiếp, Asia/Ho_Chi_Minh, gán theo ngày phục vụ ghi nhận lúc xác nhận đơn |
| Nguồn cần kết nối | Sổ đơn đã xác nhận và lịch sử hẹn; bằng chứng giao/đủ món; sổ hoàn tiền và sự cố; danh mục đơn loại trừ. Đây là hợp đồng nguồn đề xuất, chưa khẳng định hệ thống đã có đủ dữ liệu |
| Chốt và sửa số | Chờ hết các cửa sổ 48 giờ, đối soát đơn treo và dữ liệu thiếu; còn thiếu thì tạm tính. Sửa số muộn phải giữ lý do, phiên bản báo cáo và dấu vết |
| Chủ sở hữu | PM chịu trách nhiệm lời hứa giá trị; người phụ trách dữ liệu chịu trách nhiệm phép tính; trưởng vận hành xác nhận ngoại lệ |
| Cây đầu vào | `U=1.000; O=2.000; D=1.800; G=1.440; F=2; C=90%; Q=80%` |
| Phiếu công bố | `NSM=1.440 đơn; trạng thái=đã chốt; phiên bản=nsm-buatrua-v1`; hiển thị kỳ phục vụ và ngày đối soát thực tế của báo cáo |
| Cảnh báo kèm theo | Mục tiêu minh họa 1.620 đơn chưa phải cam kết; cần đo riêng lợi nhuận đóng góp, độ dài khung giờ hứa, khiếu nại và sức khỏe người giao hàng |

### Đầu ra 2: bảng nghiệm thu quy tắc đếm

Các tình huống dưới đây là kiểm thử độc lập, không cộng chúng vào tuần đường cơ sở.

| Given: dữ kiện | When: xử lý | Then: kết quả chấp nhận |
|---|---|---|
| Một đơn thật có hai sự kiện giao cùng `order_id` và đủ mọi điều kiện | Tính báo cáo tuần phục vụ | Tăng `O, D, G` mỗi đại lượng đúng 1; khách chỉ tăng `U` nếu chưa xuất hiện |
| Một đơn thật hủy sau xác nhận | Phân loại kết quả | Tính trong `O` và tập khách `U`, không vào `D` hoặc `G`; lỗi giao thành công không bị che mất |
| Đơn đặt tuần trước, ngày phục vụ đã xác nhận thuộc tuần này | Gán kỳ | `O, D, G` xét cùng tập đơn tuần này, không theo ngày tạo đơn |
| Đơn đã giao đúng giờ, đủ món nhưng mới quan sát 24 giờ | Chuẩn bị công bố | Không ghi là kết quả đã chốt; số đơn đạt điều kiện hiện biết phải mang nhãn tạm tính |
| Đơn đã giao nhưng thiếu bằng chứng đủ món khi đối soát | Tính số hiện biết | Không đưa vào `G`, ghi trạng thái chất lượng chưa xác định và số lượng thiếu; không gọi chắc chắn là đơn giao lỗi |
| Hoàn tiền toàn bộ vì lỗi dịch vụ sau 36 giờ | Chốt cửa sổ 48 giờ | Loại khỏi `G`, vẫn giữ trong `D` và `O` |
| Tuần không có đơn hợp lệ | Xuất báo cáo | `G=0`; các tỷ lệ có mẫu số 0 ghi không xác định, không điền 100% |

**Quyết định đầu-cuối:** Nhóm sử dụng `nsm-buatrua-v1` để công bố 1.440 đơn đạt cam kết của tuần đã đối soát. Cây chỉ số cho thấy có 200 đơn không giao được và 360 đơn đã giao nhưng chưa đạt cam kết. Nhóm lập giả thuyết kiểm món tác động tới `Q` và yêu cầu phân loại nguyên nhân 360 đơn trước khi chọn phạm vi thử nghiệm. Mức 1.620 đơn chỉ là kịch bản nếu `Q=90%` và các yếu tố khác giữ nguyên; chưa phê duyệt mở rộng chỉ nhờ phép tính này.

### Phân tích lựa chọn thiết kế và nhánh ngoại lệ

1. **Đếm kết quả đủ điều kiện thay vì ý định:** Đơn đặt chỉ cho biết nhu cầu; điều kiện giao đạt cam kết buộc NSM gần lời hứa với khách. Giữ `O` và `D` làm đầu vào vẫn giúp tìm nơi thất thoát.
2. **Một tập đơn và một đơn vị:** Cùng tuần phục vụ, cùng `order_id` giúp kiểm lại `G=U×F×C×Q`; không ghép khách tuần tạo đơn với kết quả tuần giao.
3. **Chất lượng là giao của các điều kiện:** Đếm trực tiếp `G` tránh giả định sai rằng đúng giờ và đủ món độc lập. Không nhân hai tỷ lệ biên để tạo kết quả đẹp hơn.
4. **Tách chốt số khỏi nhịp theo dõi:** Chờ cửa sổ 48 giờ làm chỉ số chậm hơn, nhưng tránh so sánh đơn chưa có cơ hội phát sinh hoàn tiền với đơn đã quan sát đủ. Chỉ báo vận hành sớm vẫn được xem hằng ngày với nhãn tạm tính.

**Nhánh ngoại lệ:** Nếu sau khi đã công bố 1.440 đơn, phát hiện một đơn bị hoàn tiền toàn bộ ở giờ thứ 60, nhóm không lặng lẽ xóa đơn. Theo định nghĩa v1, điều kiện 48 giờ không tự loại đơn này khỏi `G`; nhóm ghi sự cố hoàn tiền muộn, kiểm tra lý do và áp dụng chính sách điều chỉnh đã công bố. Nếu cần kéo cửa sổ lên 72 giờ, tạo v2 và tính lại lịch sử có thể tính, không đổi ngầm quy tắc v1. Ngược lại, nếu hoàn tiền thực sự diễn ra ở giờ 36 nhưng dữ liệu đến muộn, đó là dữ liệu bổ sung cho v1: điều chỉnh `G=1.439`, ghi phiên bản báo cáo mới và giữ dấu vết, vì điều kiện v1 đã bị vi phạm.

## Lỗi thường gặp và cách sửa

| Biểu hiện hoặc cách làm sai | Nguyên nhân và hệ quả thực tế | Cách sửa cụ thể |
|---|---|---|
| Chọn lượt mở ứng dụng chỉ vì có sẵn dữ liệu | Lượt mở có thể tăng khi khách liên tục kiểm tra đơn trễ, đẩy nhóm tối ưu hoạt động thay vì giá trị | Sai: xem mọi lần mở là thành công → Đúng: xác định kết quả cần nhận, so sánh ứng viên và đối chiếu phản hồi khách |
| Lấy khách theo tuần tạo đơn nhưng kết quả giao theo tuần phục vụ | Tử số, mẫu số khác tập; cây không còn phân rã đúng NSM | Gắn tập đơn theo tuần phục vụ trước, rồi tính toàn bộ `U, O, D, G` từ tập đó |
| Đếm mỗi sự kiện giao hoặc cộng khách mới và quay lại bị chồng lấn | Sự kiện gửi lại và phân nhóm không loại trừ làm phình số | Khử trùng theo `order_id`; tính `U` theo khách duy nhất và định nghĩa nhóm mới/cũ loại trừ nhau |
| Nhân tỷ lệ đúng giờ với tỷ lệ đủ món | Hai thuộc tính có thể liên hệ; tích tỷ lệ biên không biểu thị số đơn đồng thời đạt | Đếm giao các điều kiện trên từng đơn, hoặc dùng xác suất có điều kiện với mẫu số rõ ràng |
| Điền 100% khi mẫu số 0 hoặc coi dữ liệu thiếu là đã đạt | Báo cáo trông tốt dù chưa có dịch vụ hoặc chưa có bằng chứng | Hiển thị không xác định cho tỷ lệ mẫu số 0; giữ số đếm `G`, trạng thái tạm tính và số bản ghi thiếu |
| Kết luận tính năng làm tăng NSM từ một biểu đồ trước/sau | Mùa vụ, thay đổi tệp khách hoặc năng lực cung có thể giải thích kết quả | Ghi đây là liên hệ; thiết kế kiểm chứng phù hợp, kiểm tra ảnh hưởng chéo và chỉ số bảo vệ trước khi khẳng định nguyên nhân |
| Kéo dài giờ hứa hoặc tăng trợ giá để đạt mục tiêu | Số trung tâm tăng nhưng giá trị tiện lợi hay kinh tế đơn hàng xấu đi | Giữ lịch sử cam kết; theo dõi độ dài khung giờ hứa, bỏ đặt và lợi nhuận đóng góp; thống nhất ngưỡng bảo vệ trước đánh giá |

## Bài thực hành

### Bài 1. Chọn chỉ số gần giá trị

Một ứng dụng luyện từ vựng dành cho người bận rộn có ba ứng viên: lượt mở ứng dụng mỗi tuần; số học viên hoàn thành một buổi luyện và đạt kiểm tra nhớ lại sau 24 giờ; doanh thu gói năm. Lời hứa là giúp người học nhớ từ để sử dụng, không chỉ dành nhiều thời gian trong ứng dụng. Tất cả số liệu có thể đo theo người học duy nhất.

**Đầu ra:** Chọn một ứng viên NSM, giải thích vì sao hai ứng viên còn lại không thay thế được nó, ghi một quy tắc thời gian để chốt và hai chỉ số bảo vệ. Không cần đặt mục tiêu số khi chưa có đường cơ sở.

### Bài 2. Tính cây và tổng hợp đúng trọng số

Một tuần đã chốt có `U=50` khách và `O=125` đơn hợp lệ. Nhà hàng A giao 10 đơn, trong đó 9 đạt cam kết; nhà hàng B giao 100 đơn, trong đó 50 đạt cam kết. Hai nhóm đơn không chồng lấn và bao phủ toàn bộ đơn đã giao trong tuần.

**Đầu ra:** Tính `D, G, F, C, Q`, kiểm lại NSM bằng tích các đầu vào và chỉ ra sai lệch nếu lấy trung bình đơn giản 90% với 50%. Giữ phân số hoặc đủ chữ số khi nhân để tránh lỗi làm tròn.

### Bài 3. Đối soát trùng, thiếu và mẫu số 0

Dữ liệu của một tuần riêng biệt gồm các dòng sau; cửa sổ 48 giờ của đơn đã giao đều kết thúc. Các đơn thật đã xác nhận thuộc cùng tuần phục vụ. “Đủ” nghĩa là có đủ bằng chứng đúng giờ, đủ món và không hoàn toàn bộ vì lỗi dịch vụ trong 48 giờ.

| Dòng | Mã đơn | Khách | Loại đơn | Kết quả |
|---:|---|---|---|---|
| 1 | B01 | K1 | Thật | Đã giao, đủ điều kiện |
| 2 | B01 | K1 | Thật | Sự kiện gửi lại của dòng 1 |
| 3 | B02 | K1 | Thật | Đã giao, nhưng trễ |
| 4 | B03 | K2 | Thật | Đã hủy, chưa giao |
| 5 | B04 | K3 | Thật | Đã giao đúng giờ, thiếu bằng chứng đủ món |
| 6 | T01 | TEST | Thử nghiệm | Đã giao, đủ điều kiện |

**Đầu ra:** Tính `U, O, D` và số `G` hiện có bằng chứng; tính cây đầu vào, ghi trạng thái báo cáo và việc cần đối soát. Sau đó xét một tuần độc lập khác không có đơn hợp lệ: ghi NSM và trạng thái các tỷ lệ. Không cộng hai tuần thành một mẫu bài toán.

### Bài 4. Tổng hợp phương án ưu tiên và giả thuyết

Tiếp tục dùng tình huống giả định BữaTrưa và đặc tả ở trên. Một tuần phục vụ đã đủ dữ liệu có:

- 800 khách đặt đơn hợp lệ.
- 2.000 đơn hợp lệ thuộc tuần phục vụ.
- 1.700 đơn đã giao.
- 1.360 đơn giao đạt cam kết.

Nhóm có hai phương án giả định, độc lập với nhau:

- **Phương án A:** nâng tỷ lệ giao thành công lên 90%, giữ số khách, tần suất và tỷ lệ đạt chuẩn trong đơn đã giao như đường cơ sở.
- **Phương án B:** tăng số khách đặt đơn thêm 25%, giữ tần suất; vì quá tải, tỷ lệ giao thành công giảm còn 80% và tỷ lệ đạt chuẩn trong đơn đã giao còn 65%.

Hãy thực hiện:

1. Tính `F`, `C`, `Q` và NSM của tuần đường cơ sở.
2. Tính NSM cho từng phương án; so sánh mức thay đổi tuyệt đối.
3. Nêu ít nhất hai điều cần kiểm tra trước khi quyết định ưu tiên A hay B.
4. Chỉ ra lỗi nếu một báo cáo lấy tỷ lệ đơn đúng giờ nhân với tỷ lệ đơn đủ món mà chưa kiểm tra phần giao nhau.
5. Viết một giả thuyết cải thiện có đủ đầu vào, kết quả và điều kiện bảo vệ.

**Đầu ra cần nộp:** Một bảng đường cơ sở/A/B kèm phép tính; ít nhất hai điều cần kiểm tra trước ưu tiên; giải thích về tỷ lệ đồng thời; một giả thuyết có đầu vào, kết quả và điều kiện bảo vệ. Đây là bài toán độc lập, không dùng số liệu của bài 2 hoặc bài 3.

### Đáp án gợi ý bài thực hành

<details>
<summary>Mở đáp án bài 1–4 sau khi tự làm</summary>

**Bài 1.** Chọn số học viên duy nhất hoàn thành buổi luyện và đạt kiểm tra nhớ lại sau 24 giờ, tính theo tuần của buổi luyện. Chốt khi các buổi luyện trong tuần đã có đủ cơ hội kiểm tra; công bố cả tỷ lệ thiếu kết quả kiểm tra, không coi thiếu là đạt. Chỉ số này gần việc nhớ từ hơn lượt mở; doanh thu gói năm có thể tăng do giá hoặc bán trước khi người học nhận giá trị. Hai bảo vệ phù hợp là mức bỏ cuộc khi bị yêu cầu kiểm tra và số khiếu nại về tải thông báo. Cần kiểm tra thêm khả năng vận dụng từ thực tế và độ khó bài kiểm tra để tránh tăng số bằng bài quá dễ.

**Bài 2.** `D=10+100=110`, `G=9+50=59`. Vì vậy `F=125/50=2,5`, `C=110/125=88%`, `Q=59/110≈53,64%`; `NSM=50×(125/50)×(110/125)×(59/110)=59` đơn. Trung bình đơn giản ra 70% là sai vì cho hai nhà hàng cùng trọng số dù số đơn khác nhau; nếu dùng 70% sẽ suy ra 77 thay vì 59 đơn, cao hơn 18 đơn.

**Bài 3.** Gộp B01 và loại T01: `U=3; O=4; D=3; G hiện biết=1`. `F=4/3`, `C=3/4=75%`, `Q hiện biết=1/3≈33,33%`, tích bằng 1 đơn. B04 chưa được tính đạt nhưng cũng chưa đủ chứng cứ để gọi là không đủ món; báo cáo còn tạm tính và phải ghi rõ 1/3 đơn đã giao thiếu bằng chứng chất lượng, rồi đối soát vận hành. Nếu B04 đủ điều kiện sau xác minh, `G=2` và `Q=2/3`. Ở tuần không có đơn: `U=O=D=G=0`, NSM bằng 0; `F, C, Q` không xác định vì mẫu số 0. Đếm trực tiếp `G` thay vì cố nhân các tỷ lệ không xác định.

**Bài 4.**

**Đường cơ sở:**

```text
F = 2.000 / 800 = 2,5 đơn/khách
C = 1.700 / 2.000 = 85%
Q = 1.360 / 1.700 = 80%
NSM = 800 × 2,5 × 0,85 × 0,80 = 1.360 đơn
```

**Phương án A:**

```text
NSM_A = 800 × 2,5 × 0,90 × 0,80 = 1.440 đơn
Thay đổi = +80 đơn
```

**Phương án B:**

```text
U_B = 800 × 1,25 = 1.000 khách
NSM_B = 1.000 × 2,5 × 0,80 × 0,65 = 1.300 đơn
Thay đổi = −60 đơn
```

Trong các giả định này, A tạo nhiều đơn đạt cam kết hơn B. Chưa đủ cơ sở để phê duyệt đầu tư: còn thiếu chi phí và thời gian triển khai, độ tin cậy của ước lượng, tác động giữ chân và khả năng đáp ứng các ngưỡng bảo vệ. Không cộng kết quả A và B vì đây là hai phương án độc lập, không phải hai nhóm đơn khác nhau.

Hai tỷ lệ đúng giờ và đủ món là tỷ lệ của hai thuộc tính trên tập đơn. Nếu chúng có liên hệ, tích hai tỷ lệ biên không bằng tỷ lệ đơn cùng thỏa cả hai. Cách tính trực tiếp là đếm đơn đồng thời đúng giờ và đủ món, rồi áp dụng thêm các điều kiện còn lại của NSM.

Một giả thuyết hợp lệ có thể là: “Với nhà hàng có nhiều đơn thiếu món giờ cao điểm, danh sách kiểm món trước bàn giao sẽ giảm tỷ lệ thiếu món và nâng `Q`, với điều kiện thời gian chuẩn bị và tỷ lệ giao trễ không vượt ngưỡng đã thống nhất trước thử nghiệm.” Giả thuyết này vẫn cần dữ liệu đường cơ sở, thiết kế kiểm chứng và tiêu chí quyết định; không phải lời hứa kết quả.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao doanh thu vẫn cần theo dõi nhưng không tự động là NSM tốt nhất cho một sản phẩm?
2. “Làm lại màn hình đặt món” và “tỷ lệ hoàn tất đặt đơn hợp lệ” khác nhau ở vai trò gì trong cây đầu vào?
3. Đẳng thức `G=U×F×C×Q` chứng minh điều gì, và chưa chứng minh điều gì về một tính năng kiểm món?
4. Nếu tỷ lệ đúng hẹn tăng sau khi khung giờ hứa được kéo rộng, bạn cần kiểm tra gì trước khi gọi đó là tăng giá trị?
5. Vì sao so NSM đã chốt tuần trước với NSM đang tạm tính tuần này có thể dẫn tới quyết định sai?
6. Khi nào nên đổi phiên bản NSM, và vì sao không được âm thầm sửa toàn bộ báo cáo cũ?

### Đáp án gợi ý tự kiểm tra

<details>
<summary>Mở đáp án câu 1–6</summary>

1. Doanh thu đo kết quả kinh doanh, nhưng có thể thay đổi vì giá hoặc cách bán chứ không phải thêm kết quả tốt cho khách. NSM cần gần lời hứa giá trị; xem cả hai giúp kiểm tra tính bền vững thay vì bỏ qua doanh thu.
2. Làm lại màn hình là sáng kiến; tỷ lệ hoàn tất là kết quả hành vi đo được. Phải nêu cơ chế và kiểm chứng sáng kiến có cải thiện tỷ lệ đó mà không hại chất lượng đơn hay không.
3. Đẳng thức xác nhận cách phân rã cùng một tập đơn với mẫu số hợp lệ. Nó không chứng minh tính năng làm `Q` tăng; muốn kết luận nguyên nhân cần thiết kế kiểm chứng và kiểm tra yếu tố gây nhiễu/ảnh hưởng chéo.
4. Kiểm tra độ dài khung giờ hứa, tỷ lệ bỏ đặt, cảm nhận tiện lợi và lịch sử cam kết. Nới lời hứa làm chuẩn đạt dễ hơn, nên đúng hẹn tăng không đủ chứng minh khách nhận dịch vụ tốt hơn.
5. Tuần tạm tính chưa đủ thời gian quan sát hoặc còn thiếu dữ liệu, có thể thiếu cả đơn tốt lẫn hoàn tiền. Cần so cửa sổ và mức hoàn tất tương đương, hiển thị rõ độ trễ thay vì diễn giải chênh lệch là tăng/giảm thật.
6. Đổi khi lời hứa giá trị, phạm vi hoặc quy tắc đo thực sự thay đổi và có lý do được ghi nhận, không vì không đạt mục tiêu. Phiên bản và điểm đứt gãy giúp phân biệt thay đổi định nghĩa với thay đổi sản phẩm; tính lại lịch sử hoặc chạy song song khi có thể.

</details>

## Checklist nghiệm thu

- [ ] Viết được lời hứa giá trị có đối tượng, nhu cầu và kết quả nhận được; NSM đo kết quả đó thay vì chỉ thao tác.
- [ ] Ghi tên, đơn vị, khóa đếm, chủ sở hữu và phiên bản định nghĩa trong hồ sơ chỉ số.
- [ ] Xác định tập đơn hợp lệ và lý do loại trừ; đơn hủy/thất bại vẫn xuất hiện đúng mẫu số đầu vào.
- [ ] Dùng cùng tuần phục vụ, múi giờ và tập đơn cho `U, O, D, G`; kiểm tra `G≤D≤O` và `U≤O`.
- [ ] Kiểm lại `G=U×F×C×Q` bằng phân số chưa làm tròn khi mẫu số khác 0; tỷ lệ tổng dùng tổng tử số/tổng mẫu số.
- [ ] Có ca kiểm thử sự kiện trùng, đơn đặt trước, đơn hủy và điều kiện chất lượng đồng thời.
- [ ] Khi mẫu số 0, hiển thị không xác định cho tỷ lệ; khi thiếu dữ liệu, ghi số lượng thiếu và không mặc định đạt.
- [ ] Báo cáo hiển thị kỳ, phiên bản, mức hoàn tất, cửa sổ 48 giờ và quy tắc sửa số muộn có lưu vết.
- [ ] Mỗi sáng kiến nêu đầu vào kỳ vọng, cơ chế giả thuyết, cách kiểm chứng và ngưỡng bảo vệ đã thống nhất trước đánh giá.
- [ ] Đối chiếu kết quả theo phân đoạn, phản hồi khách, giữ chân và kinh tế đơn hàng trước khi mở rộng hoặc đổi NSM.

## Kết luận

Xây dựng North Star Metric bắt đầu từ kết quả có giá trị cho người dùng, sau đó mới chọn cách đếm. Một định nghĩa tốt phải đủ rõ để tính lại, đủ gần giá trị để dẫn hướng và đủ thận trọng để không che khuất tác dụng phụ.

Cây đầu vào giúp chuyển hướng chiến lược thành các cơ hội mà nhóm có thể tác động. Luôn phân biệt đẳng thức số học với giả thuyết nhân quả, đọc cùng các chỉ số bảo vệ và kiểm tra giá trị dài hạn. Khi đó NSM trở thành công cụ học và ưu tiên sản phẩm, thay vì một con số để làm đẹp báo cáo.

## Tài liệu tham khảo

1. [Amplitude — About the North Star Framework](https://www.amplitude.com/books/north-star/about-north-star-framework)  
   Tra cứu mối liên hệ giữa giá trị khách hàng, North Star Metric và các yếu tố đầu vào trong cùng một khung quản trị sản phẩm.
2. [Mixpanel — What is a North Star metric?](https://mixpanel.com/blog/north-star-metric/)  
   Tra cứu cách lựa chọn chỉ số trung tâm, tổ chức cây chỉ số và gắn trách nhiệm theo dõi cho từng chỉ số.
3. [Microsoft Research — Patterns of Trustworthy Experimentation: During-Experiment Stage](https://www.microsoft.com/en-us/research/articles/patterns-of-trustworthy-experimentation-during-experiment-stage/)  
   Tra cứu bộ chỉ số mục tiêu, chẩn đoán, bảo vệ, chất lượng dữ liệu và cách phân đoạn khi kiểm chứng tác động sản phẩm.
