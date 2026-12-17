# Thực hành chia tải khi chuyến chính không đủ chỗ cho toàn bộ hàng

> **Trọng tâm bài học:** Lập và thực thi phương án chia tải theo từng mã kiện khi chuyến chính thiếu sức chứa, đồng thời giữ đúng hạn tiếp nhận và quy tắc không chia nhóm. **Nguyên tắc cốt lõi:** Một phương án chỉ hợp lệ khi đồng thời vừa kg, vừa m³, phù hợp điều kiện xếp thực tế và truy được trách nhiệm bàn giao; có tên trên phương án không đồng nghĩa đã xếp, đã giao hoặc đã thu COD.

## Mục tiêu học tập

- Tính phần thiếu và phần sức chứa còn lại theo cả kg lẫn m³ sau khi giữ chỗ cho hàng bắt buộc.
- Phân biệt chia chuyến theo kiện với chia đơn, giao một phần và phát sinh nghĩa vụ COD.
- So sánh ít nhất hai phương án theo ràng buộc cứng và thứ tự ưu tiên đã được duyệt.
- Thiết kế điều chuyển có kiểm soát khi thiếu kiện, quét trùng, mất kết nối hoặc sự kiện đến sai thứ tự.
- Kiểm chứng bảng kê theo từng mã kiện và viết tiêu chí nghiệm thu gắn với bằng chứng bàn giao, giao hàng và đối soát COD.

## Bối cảnh và phạm vi

Trong gom chuyến, việc chuyến chính không chở hết hàng không đồng nghĩa với việc phải mở thêm đơn hàng, tách tất cả đơn thành nhiều phần hoặc nhồi đầy xe bằng mọi giá. Người phân tích nghiệp vụ cần làm rõ **kiện nào được đi chuyến nào, theo ràng buộc nào, ai chịu trách nhiệm và bằng chứng nào xác nhận hàng đã thực sự được xếp**.

Bài này tập trung vào quyết định chia tải tại kho xuất: so sánh sức chứa khả dụng với lượng hàng chờ đi, chọn phương án chuyến chính và chuyến bổ sung, rồi chuyển phương án thành quy tắc vận hành có thể nghiệm thu. Hàng hóa trong tình huống là hàng khô thông thường, hợp pháp; không có hàng nguy hiểm, hàng lạnh hoặc yêu cầu vận chuyển đặc biệt.

## 1. Phân biệt đối tượng trước khi tính tải

| Đối tượng | Ý nghĩa trong bài | Không được suy diễn |
|---|---|---|
| Đơn hàng | Yêu cầu của khách và các cam kết giao, thu hộ, cho phép giao một phần | Một đơn luôn tương ứng một kiện hoặc một chuyến |
| Kiện hàng | Đơn vị vật lý có mã riêng, khối lượng và thể tích đã đóng gói | Có thể chia nhỏ một kiện bằng cách sửa số liệu trên hệ thống |
| Vận đơn | Hồ sơ vận chuyển liên kết các kiện thuộc phạm vi theo dõi | Đổi chuyến bắt buộc sinh vận đơn mới hoặc tăng số tiền COD |
| Chuyến vận tải | Một lần xe thực hiện hành trình có sức chứa và giờ chốt xác định | Có tên trong phương án là đã xếp lên xe hoặc đã rời kho |
| Lần giao | Một lần nhân viên giao nhận thực sự tiếp cận người nhận và ghi kết quả | Đổi chuyến trung chuyển là phát sinh thêm một lần giao |

Trong tình huống này, mỗi đơn có một vận đơn, một vận đơn có nhiều kiện. Quan hệ này là **giả định của bài**, không phải quy tắc bắt buộc cho mọi doanh nghiệp. Khi chia tải, giữ nguyên mã đơn, mã vận đơn và mã kiện; chỉ thay liên kết kiện–chuyến theo lịch sử điều chuyển. Nếu doanh nghiệp buộc phát hành chứng từ mới khi đổi chuyến, phải có quy tắc liên kết và hủy hiệu lực chứng từ cũ, không tự nhân đôi hồ sơ đang có hiệu lực.

Cũng cần tách hai sự cho phép:

- **Cho phép chia chuyến:** các kiện của một đơn có thể đi những chuyến trung chuyển khác nhau.
- **Cho phép giao một phần:** người nhận có thể nhận một số kiện trước và thanh toán theo thỏa thuận tương ứng.

Hai điều này không tự suy ra nhau. Một đơn đi hai chuyến vẫn có thể phải chờ đủ kiện tại điểm phát mới được giao cùng nhau.

## 2. Dữ kiện tình huống

Toàn bộ mã, số lượng, mốc giờ và quy tắc dưới đây là dữ liệu giả định để thực hành. Các thời điểm thuộc cùng một ngày vận hành, cùng múi giờ; không cộng thêm một tình huống khác vào bộ số liệu này.

### 2.1. Chuyến và năng lực khả dụng

Kho `WH-A` cần chuyển hàng đến điểm trung chuyển `HUB-B`.

| Thuộc tính | Chuyến chính `T1` | Chuyến bổ sung `T2` |
|---|---:|---:|
| Giờ chốt bảng kê | 15:45 | 17:15 |
| Giờ rời kho dự kiến | 16:00 | 17:30 |
| Giờ đến HUB-B dự kiến | 20:00 | 21:30 |
| Giờ hoàn tất tiếp nhận dự kiến tại HUB-B | 20:15 | 21:45 |
| Khối lượng còn nhận thêm | 680 kg | 420 kg |
| Thể tích còn nhận thêm | 4,2 m³ | 3,0 m³ |

Năng lực trên là **phần còn trống đã được bộ phận vận hành xác nhận**, sau khi trừ hàng đã có trên xe và phần không được sử dụng. Không cộng lại các phần đó để “tăng” sức chứa. Các bảng tính trong bài chỉ tính lượng hàng nhận thêm, không phải toàn bộ hàng trên xe.

Đã xác nhận cả hai xe phù hợp tuyến, cửa xe và vị trí xếp vừa từng kiện; hàng tương thích và phương án phân bố tải, chằng giữ được người phụ trách xếp tải kiểm tra. Việc tổng kg và m³ không vượt giới hạn chỉ là điều kiện cần. Nếu kiểm tra thực tế cho thấy kiện không vừa vị trí, không thể xếp chồng hoặc phân bố tải không phù hợp thì phương án phải quay lại bước lập tải.

### 2.2. Hàng chờ xuất

Tất cả 12 kiện đã sẵn sàng tại khu chờ xuất lúc 15:00. Khối lượng và thể tích là số đã đo sau đóng gói, không phải số ước tính từ đơn bán hàng.

| Đơn / vận đơn | Các mã kiện | Số kiện | Mỗi kiện: kg / m³ | Cả nhóm: kg / m³ | Hạn hoàn tất tiếp nhận tại HUB-B | Quy tắc chia |
|---|---|---:|---:|---:|---|---|
| `OD-A` / `WB-A` | `PK-A1`, `PK-A2`, `PK-A3` | 3 | 80 / 0,5 | 240 / 1,5 | 20:30 | Không chia chuyến, không giao một phần |
| `OD-B` / `WB-B` | `PK-B1`, `PK-B2` | 2 | 100 / 0,8 | 200 / 1,6 | 20:30 | Không chia chuyến, không giao một phần |
| `OD-C` / `WB-C` | `PK-C1`, `PK-C2` | 2 | 70 / 0,5 | 140 / 1,0 | 22:00 | Không chia chuyến, không giao một phần |
| `OD-D` / `WB-D` | `PK-D1`, `PK-D2`, `PK-D3` | 3 | 50 / 0,4 | 150 / 1,2 | 22:00 | Được chia chuyến và giao một phần theo thỏa thuận |
| `OD-E` / `WB-E` | `PK-E1`, `PK-E2` | 2 | 60 / 0,3 | 120 / 0,6 | 22:00 | Không chia chuyến, không giao một phần |
| **Tổng** | | **12** | | **850 / 5,9** | | |

Hạn trong bảng là hạn **tiếp nhận tại điểm trung chuyển**, chưa phải thời hạn khách phải nhận được hàng. Muốn đánh giá cam kết giao khách còn phải có năng lực chia chọn, tuyến phát và lịch giao sau HUB-B.

### 2.3. Quy tắc ưu tiên và thu hộ

Điều phối đã thống nhất thứ tự ra quyết định:

1. Không vượt sức chứa, không vi phạm điều kiện xếp và quy tắc chia chuyến.
2. Đưa đủ các nhóm hàng đến HUB-B trước hạn tiếp nhận. Với lịch hiện có, `OD-A` và `OD-B` bắt buộc đi T1.
3. Trong các phương án đạt điều kiện trên, ưu tiên không chia một đơn sang nhiều chuyến, kể cả khi đơn đó cho phép chia.
4. Nếu vẫn có nhiều phương án, chọn phương án có khối lượng hàng nhận thêm trên T1 lớn hơn.

Đây là thứ tự ưu tiên của tình huống, không phải công thức tối ưu phổ quát. Nếu hợp đồng, chi phí hoặc lịch xe thay đổi thì phải xác nhận lại mục tiêu trước khi tính lại.

| Đơn | Nghĩa vụ COD của cả đơn | Quy tắc khi giao khách |
|---|---:|---|
| OD-A | 0 đồng | Đã thanh toán trước |
| OD-B | 1.200.000 đồng | Chỉ giao và thu khi đủ hai kiện |
| OD-C | 600.000 đồng | Chỉ giao và thu khi đủ hai kiện |
| OD-D | 900.000 đồng | Đã thỏa thuận thu 300.000 đồng cho mỗi kiện thực nhận |
| OD-E | 0 đồng | Đã thanh toán trước |
| **Tổng** | **2.700.000 đồng** | Không tăng khi chia chuyến |

Bảng COD là nghĩa vụ dự kiến cho chặng giao cuối. Tài xế trung chuyển T1/T2 không thu khoản COD này khi xếp xe. Không ghi “đã thu” chỉ vì vận đơn đã xuất kho. Quy tắc chia 300.000 đồng/kiện của OD-D là thỏa thuận riêng trong bài; không tự chia đều COD cho đơn khác.

## 3. Chuẩn bị sản phẩm mẫu: tự lập phương án trước khi đối chiếu

### Yêu cầu 1: kiểm tra thiếu chỗ

1. Chứng minh vì sao T1 không thể nhận cả 12 kiện.
2. Sau khi giữ chỗ cho OD-A và OD-B, T1 còn bao nhiêu kg và m³?
3. Vì sao phương án đưa thêm toàn bộ OD-D lên T1 không hợp lệ dù vẫn còn dư tải trọng?

### Yêu cầu 2: chọn phương án chia tải

Lập một bảng có từng mã kiện, chuyến được phân, khối lượng, thể tích và hạn tiếp nhận. Với mỗi chuyến, tính tổng số kiện, kg, m³ và phần còn trống. Kiểm tra:

- Mỗi kiện xuất hiện đúng một lần.
- Các nhóm không được chia chuyến vẫn đi cùng nhau.
- Tất cả nhóm đạt hạn tiếp nhận dự kiến.
- Phương án tuân theo đúng thứ tự ưu tiên đã thống nhất.

So sánh ít nhất hai phương án khả thi. Nếu chọn phương án có kg trên T1 thấp hơn phương án khác, giải thích lợi ích nghiệp vụ đã được ưu tiên cao hơn.

### Yêu cầu 3: đưa phương án vào vận hành

Mô tả điều kiện để chuyển một kiện từ “được phân chuyến” sang “đã xếp xác nhận”, ai bàn giao cho ai, và tình huống nào phải chặn chốt chuyến. Viết cách xử lý khi:

- Cùng một kiện được quét hai lần lên T1.
- Hai người đồng thời phân cùng một kiện cho T1 và T2.
- Thiết bị báo đã quét nhưng chưa đồng bộ được.
- Cập nhật trạng thái đến sai thứ tự sau khi chuyến đã chốt.

### Yêu cầu 4: thay đổi trước giờ chốt

Xét **một nhánh thay thế độc lập**: lúc 15:35, PK-C1 đã được xác nhận xếp T1 nhưng PK-C2 không tìm thấy ở khu chờ. Kho xác nhận sẽ không tìm kịp trước 15:45. Đến 16:20 mới tìm được PK-C2; kiện nguyên vẹn, mã và số đo không đổi.

Hãy điều chỉnh phương án mà không chia chuyến OD-C. Cần những bằng chứng nào trước khi lấy OD-E từ T2 sang T1? Nếu việc điều chuyển không kịp chốt T1 thì được và không được làm gì?

### Yêu cầu 5: kiểm tra tác động COD

Ở một lần giao sau khi hàng đến điểm phát, người nhận OD-D chỉ nhận PK-D1, từ chối nhận hai kiện còn lại trong lần đó. Người giao thực thu 300.000 đồng, có bằng chứng cho đúng một kiện đã giao. Xác định trạng thái đơn, trạng thái ba kiện, số COD đã thu và số còn phải xử lý. Không giả định hai kiện chưa giao đã hoàn kho.

---

## 4. Sản phẩm mẫu: tính tải và chọn phương án

Đây là đầu ra hoàn chỉnh cho tình huống ở mục 2: yêu cầu 1–2 được trả lời tại mục 4; yêu cầu 3 tại mục 5–6; yêu cầu 4 tại mục 7; yêu cầu 5 tại mục 8. Bảng phân kiện, quy trình bàn giao và bảng nghiệm thu ở mục 9 tạo thành một bộ đặc tả có thể đem đối chiếu với thực tế kho, không chỉ là phép tính chọn xe.

### 4.1. Thiếu chỗ nằm ở cả hai chiều

Nếu dồn toàn bộ hàng lên T1:

```text
Khối lượng cần: 850 kg > 680 kg, vượt 170 kg.
Thể tích cần:   5,9 m³ > 4,2 m³, vượt 1,7 m³.
```

Không được chỉ chuyển “170 kg bất kỳ” sang T2 rồi kết luận đã đủ chỗ. Lượng chuyển còn phải giải phóng đủ thể tích, giữ nguyên nhóm bắt buộc và phù hợp hạn tiếp nhận.

Giữ OD-A và OD-B trên T1:

```text
Đã giữ:      240 + 200 = 440 kg; 1,5 + 1,6 = 3,1 m³; 5 kiện.
Còn khả dụng: 680 - 440 = 240 kg; 4,2 - 3,1 = 1,1 m³.
```

OD-D nguyên nhóm cần 150 kg và 1,2 m³. Ghép A+B+D tạo 590 kg nhưng chiếm 4,3 m³, vượt 0,1 m³. Không được làm tròn 4,3 thành 4,2 hoặc cho rằng dư kg có thể bù phần thiếu m³.

### 4.2. So sánh những phương án đáng cân nhắc

| Phương án | Hàng thêm lên T1 ngoài A+B | T1: kg / m³ | T2: kg / m³ | Kết luận |
|---|---|---:|---:|---|
| P1 | C | 580 / 4,1 | 270 / 1,8 | Khả thi, không chia đơn |
| P2 | E | 560 / 3,7 | 290 / 2,2 | Khả thi, không chia đơn nhưng ít kg trên T1 hơn P1 |
| P3 | E và D1 | 610 / 4,1 | 240 / 1,8 | Khả thi về ràng buộc cứng nhưng OD-D bị chia chuyến |
| P4 | D nguyên nhóm | 590 / 4,3 | 260 / 1,6 | Không hợp lệ vì T1 vượt thể tích |
| P5 | C và E | 700 / 4,7 | 150 / 1,2 | Không hợp lệ vì T1 vượt cả kg và m³ |

**Chọn P1 theo thứ tự ưu tiên đã cho.** P3 đưa được nhiều hơn 30 kg lên T1, nhưng phải chia OD-D. Vì tránh chia đơn đứng trước tối đa kg, P3 không phải lựa chọn được ưu tiên. Không đổi thước đo sau khi đã thấy một phương án “đẹp tải” hơn.

Với điều kiện không chia đơn, sau A+B chỉ còn C hoặc E có thể bổ sung nguyên nhóm. D không vừa thể tích; C+E cũng không vừa. C có 140 kg, cao hơn E 120 kg, nên P1 được chọn ở bước so sánh cuối.

### 4.3. Bảng phân kiện của phương án chọn

Bảng phân công chi tiết để kho đối chiếu từng mã trước khi xếp:

| Mã kiện | Vận đơn | Chuyến | Kg | m³ | Hạn hoàn tất tiếp nhận |
|---|---|---|---:|---:|---|
| PK-A1 | WB-A | T1 | 80 | 0,5 | 20:30 |
| PK-A2 | WB-A | T1 | 80 | 0,5 | 20:30 |
| PK-A3 | WB-A | T1 | 80 | 0,5 | 20:30 |
| PK-B1 | WB-B | T1 | 100 | 0,8 | 20:30 |
| PK-B2 | WB-B | T1 | 100 | 0,8 | 20:30 |
| PK-C1 | WB-C | T1 | 70 | 0,5 | 22:00 |
| PK-C2 | WB-C | T1 | 70 | 0,5 | 22:00 |
| PK-D1 | WB-D | T2 | 50 | 0,4 | 22:00 |
| PK-D2 | WB-D | T2 | 50 | 0,4 | 22:00 |
| PK-D3 | WB-D | T2 | 50 | 0,4 | 22:00 |
| PK-E1 | WB-E | T2 | 60 | 0,3 | 22:00 |
| PK-E2 | WB-E | T2 | 60 | 0,3 | 22:00 |

| Chuyến | Các kiện nhận thêm | Số kiện | Tổng kg | Tổng m³ | Còn kg | Còn m³ |
|---|---|---:|---:|---:|---:|---:|
| T1 | PK-A1, PK-A2, PK-A3, PK-B1, PK-B2, PK-C1, PK-C2 | 7 | 580 | 4,1 | 100 | 0,1 |
| T2 | PK-D1, PK-D2, PK-D3, PK-E1, PK-E2 | 5 | 270 | 1,8 | 150 | 1,2 |
| **Tổng trong phạm vi bài** | **12 mã khác nhau** | **12** | **850** | **5,9** | | |

T1 sử dụng khoảng 85,3% phần kg còn nhận thêm và 97,6% phần thể tích còn nhận thêm. T2 lần lượt khoảng 64,3% và 60%. Đây không phải tỷ lệ sử dụng toàn xe vì chưa cộng hàng đã có từ trước.

T1 còn 100 kg nhưng chỉ còn 0,1 m³; không kiện nào trong nhóm đang chờ vừa phần thể tích này. Dư tải không tự chứng minh phương án kém. Phần dư là hệ quả của kích thước kiện và quy tắc giữ nhóm, không phải quyền nhận thêm hàng vượt thể tích.

Kiểm tra hạn:

- A và B được tiếp nhận dự kiến lúc 20:15, trước hạn 20:30.
- C đi T1, được tiếp nhận dự kiến lúc 20:15, trước hạn 22:00.
- D và E đi T2, được tiếp nhận dự kiến lúc 21:45, trước hạn 22:00.

A/B đi T1 và D/E đi T2 chỉ có 15 phút đệm so với hạn tiếp nhận tương ứng. C đi T1 có 105 phút đệm; nếu đổi C sang T2 thì chỉ còn 15 phút. Nếu điều phối cập nhật giờ đến hoặc tốc độ tiếp nhận làm mất khoảng đệm này, phải đánh giá lại ngay; phương án vừa sức chứa chưa chắc còn đạt hạn. Các mốc trên là dự kiến, không được ghi thành thời điểm tiếp nhận thực tế.

### 4.4. Vì sao bộ đặc tả chọn thiết kế này?

1. **Giữ ràng buộc cứng tách khỏi ưu tiên:** vượt 0,1 m³ vẫn bị loại dù dư kg; sau đó mới so việc chia đơn và khối lượng T1. Cách tách này khiến người duyệt giải thích được vì sao P1 thắng P3, tránh thay mục tiêu theo kết quả tính.
2. **Giữ chỗ và xác nhận xếp là hai bằng chứng khác nhau:** giữ chỗ ngăn hai người cấp cùng kiện hoặc cùng sức chứa, còn quét tại cửa xe chứng minh thực thi. Đối chiếu hai tập mã trước chốt phát hiện kiện có trong kế hoạch nhưng chưa thực sự lên xe.
3. **Dùng phiên bản và sự kiện thay vì sửa đè chuyến:** dỡ C1, giải phóng chỗ cũ và xếp lại đều phải có dấu vết. Nhờ đó HUB-B đối chiếu đúng bảng kê cuối, còn sự kiện đến trễ không âm thầm đổi trách nhiệm sau bàn giao.
4. **Tách nghĩa vụ COD khỏi chia tải:** 2.700.000 đồng thuộc các nghĩa vụ đã thỏa thuận, không thuộc số chuyến. Bằng chứng giao theo kiện và bảng kê thực thu mới quyết định phần đã hoàn tất, tránh nhân đôi tiền khi hàng đi nhiều xe.

**Nhánh biên của sản phẩm mẫu:** mục 7 thay nhóm C bằng E khi thiếu C2 và có phương án dự phòng nếu E không kịp xếp; mục 8 kiểm tra giao một phần. Hai nhánh dùng lại đúng mã và số liệu gốc nhưng độc lập với nhau, không cộng dồn tải hay tiền giữa các nhánh.

## 5. Từ bảng phân tải đến bàn giao thực tế

### 5.1. Trình tự xử lý

1. **Chốt tập hàng đủ điều kiện:** kiểm tra mã kiện, vị trí, số đo, tình trạng bao bì, quy tắc chia và thời hạn. Kiện đang bị giữ để xử lý bất thường không được coi là hàng sẵn sàng.
2. **Giữ chỗ theo phiên bản phương án:** phân từng kiện vào T1 hoặc T2, trừ năng lực khả dụng một lần. Mã kiện đã được giữ chỗ ở chuyến khác không được nhận thêm một giữ chỗ đang có hiệu lực.
3. **Đưa hàng ra khu xếp riêng theo chuyến:** danh sách phân tải hỗ trợ tìm và điều động hàng, chưa phải chứng cứ đã xếp.
4. **Quét xác nhận tại đúng cửa và đúng xe:** đối chiếu kiện–chuyến, nhóm không chia, năng lực còn lại và vị trí xếp đã duyệt. Kiện ngoài danh sách không tự được bổ sung chỉ bằng thao tác quét.
5. **Đối chiếu trước chốt:** so ba tập mã “phân chuyến”, “đã xếp xác nhận”, “thực tế bàn giao”. Mọi chênh lệch phải được giải quyết hoặc lập ngoại lệ được phê duyệt trước khi phát hành bảng kê cuối.
6. **Chốt bảng kê và bàn giao:** kho xuất và tài xế/người nhận bàn giao xác nhận phiên bản bảng kê, tổng kiện, tình trạng và niêm phong nếu áp dụng. Chỉ xác nhận rời kho khi điều kiện xuất phát đã đủ.
7. **Tiếp nhận tại HUB-B:** quét và đối chiếu với đúng bảng kê đã chốt; ghi thiếu, thừa, hỏng theo từng mã kiện và lập người tiếp nhận trách nhiệm.

Không gộp bước 2 và bước 4 thành một trạng thái “đã lên xe”. Phương án chỉ là cam kết sử dụng chỗ; lần quét và bàn giao mới là căn cứ xác nhận di chuyển thực tế.

### 5.2. Các trạng thái gợi ý cho tình huống

```mermaid
flowchart TD
    A["Kiện sẵn sàng tại WH-A"] --> B["Giữ chỗ trên đúng một chuyến"]
    B --> C["Quét xếp và xác nhận trung tâm"]
    C --> D{"Đủ nhóm, khớp bảng kê và hết chờ đồng bộ?"}
    D -->|Có| E["Chốt phiên bản và bàn giao hai bên"]
    E --> F["Xác nhận rời WH-A"]
    F --> G["Tiếp nhận và đối chiếu tại HUB-B"]
    D -->|Không| H["Chặn chốt và mở xử lý sai lệch"]
    C -->|Cần đổi chuyến| I["Xác nhận dỡ và bàn giao ngược nếu cần"]
    I --> J["Giải phóng giữ chỗ cũ và duyệt phương án mới"]
    J --> B
    H -->|Đã đối chiếu và sửa hợp lệ| B
```

Nếu cần đổi chuyến sau khi đã xếp, phải có bước xác nhận dỡ khỏi chuyến cũ, giải phóng giữ chỗ cũ, phân chuyến mới rồi xác nhận xếp mới. Không sửa đè mã chuyến trên một bản ghi khiến mất dấu lần đã xếp trước đó.

Trạng thái vận tải này độc lập với “đã giao khách”, “giao một phần” và “đã thu COD”. Các trạng thái đơn và vận đơn được tổng hợp từ kết quả của các kiện và quy tắc nghiệp vụ, không lấy trạng thái nhanh nhất của một kiện để áp cho cả nhóm.

### 5.3. Ai quyết định và ai giữ hàng?

| Công việc | Chủ thể chính trong tình huống | Bằng chứng cần giữ |
|---|---|---|
| Duyệt phương án, xử lý xung đột ưu tiên | Điều phối chuyến | Phiên bản phương án, lý do chọn, người duyệt |
| Xác nhận kiện sẵn sàng, xếp/dỡ | Kho xuất | Mã kiện, lần quét, vị trí, người thao tác, kết quả kiểm tra |
| Nhận bàn giao vận chuyển | Tài xế/người nhận bàn giao cùng kho | Bảng kê đã chốt, thời điểm, xác nhận hai bên, sai lệch nếu có |
| Nhận hàng đầu đến | HUB-B | Tập kiện nhận thực tế, tình trạng, biên bản thiếu/thừa |
| Thực hiện giao và thu hộ về sau | Bộ phận giao nhận | Mã lần giao, bằng chứng giao theo kiện, số tiền thực thu |
| Đối soát COD | Bộ phận đối soát | Nghĩa vụ phải thu, thực thu, đã nộp, chênh lệch và người xử lý |

Điểm chuyển trách nhiệm phải theo xác nhận bàn giao đã thỏa thuận. Không mặc định một lần quét đơn lẻ đã đủ chuyển mọi trách nhiệm từ kho sang tài xế nếu quy trình còn yêu cầu kiểm đếm và xác nhận chung.

## 6. Quy tắc dữ liệu giúp phương án không bị sai khi thực thi

### Nhật ký tối thiểu

Một sự kiện xếp hoặc dỡ cần có: mã sự kiện duy nhất, mã kiện, mã chuyến, loại thao tác, người và thiết bị thao tác, vị trí, thời điểm phát sinh, thời điểm hệ thống nhận, phiên bản phương án/bảng kê liên quan, kết quả chấp nhận hoặc lý do từ chối. Sự kiện sửa sai phải tham chiếu sự kiện bị sửa và lý do; không xóa dấu vết gốc.

Khối lượng và thể tích dùng để tính phải truy được về phiên bản số đo của kiện. Nếu cân đo lại làm thay đổi khả năng xếp, phương án phải được kiểm tra lại trước chốt, không chỉ cập nhật con số hiển thị.

### Những xung đột phải dự kiến

| Tình huống | Quy tắc mong muốn | Kết quả vận hành |
|---|---|---|
| Gửi lại đúng cùng mã sự kiện | Chỉ có một tác động nghiệp vụ | Không tăng số kiện hoặc trừ sức chứa lần hai |
| Quét cùng kiện lên cùng chuyến bằng mã sự kiện khác | Nhận diện kiện đã ở trạng thái xếp trên chuyến; lưu lần quét trùng nhưng không cộng tải | Người quét thấy “đã xác nhận”, không tạo kiện thứ hai |
| T1 và T2 cùng yêu cầu giữ một kiện | Chỉ một liên kết giữ chỗ đang có hiệu lực được chấp nhận; yêu cầu còn lại báo xung đột | Không có hai bảng kê cùng nhận quyền vận chuyển một kiện |
| Kiện đang xếp T1 bị quét lên T2 | Chặn chuyển trực tiếp, yêu cầu quy trình dỡ/đổi chuyến | Tồn vật lý và lịch sử điều chuyển khớp nhau |
| Thiết bị mất kết nối | Đánh dấu thao tác chờ đồng bộ, không hiển thị như xác nhận trung tâm | Điều phối biết phần dữ liệu chưa đủ để chốt |
| Bản ghi cũ đến sau khi chuyến đã rời kho | Đối chiếu sự kiện, phiên bản và quan hệ trước–sau; không áp “bản đến sau thắng” | Không kéo kiện từ “đã rời kho” ngược về “đã giữ chỗ” |
| Yêu cầu đổi bảng kê sau khi đã chốt | Không sửa âm thầm; đưa vào xử lý ngoại lệ có người duyệt và bằng chứng thực tế | Không xuất hiện phiên bản mà hai đầu bàn giao hiểu khác nhau |

Trong bài này, quy tắc an toàn vận hành là **không cho rời kho khi còn sự kiện xếp/dỡ chưa được hệ thống trung tâm xác nhận**. Mất kết nối kéo dài phải được báo điều phối; chậm xuất phát là một ngoại lệ cần xử lý, không phải lý do tự bỏ điều kiện chốt. Nếu doanh nghiệp sử dụng phương án bàn giao dự phòng bằng giấy, đó phải là một quy trình được phê duyệt riêng với cách đối chiếu sau phục hồi, không do nhân viên tự tạo tại thời điểm mất mạng.

Ví dụ xử lý cập nhật trễ trên phương án P1:

| Phát sinh | Hệ thống nhận | Sự kiện | Cách xử lý |
|---|---|---|---|
| 15:20 | 15:20 | `EV-101`: xếp PK-C1 lên T1, được xác nhận | Ghi nhận một kiện và một lần chiếm chỗ |
| 15:20 | 16:05 | Gửi lại `EV-101` do thiết bị thử lại | Trả kết quả cũ, không cộng tải |
| 15:21 | 16:06 | `EV-102`: một lần quét khác cũng báo xếp PK-C1 lên T1 | Lưu dấu quét trùng, không thay trạng thái và không thay bảng kê |

T1 chỉ được chốt khi bản xác nhận cần thiết đã có trước giờ chốt. Hai lần truyền trễ ở ví dụ không được dùng để bù cho một kiện thật sự chưa được xác nhận. Nếu sự kiện trễ báo **dỡ hàng** hoặc một thông tin trái với bảng kê, phải mở đối chiếu với người giữ hàng, không tự bỏ qua như quét trùng.

## 7. Tự đối chiếu nhánh thiếu PK-C2 trước giờ chốt

Nhánh này **thay thế** phương án thực thi ban đầu, không cộng thêm hàng hoặc cộng thêm tiền COD.

Không được cho PK-C1 đi một mình vì OD-C không được chia chuyến. Nếu chuyển C sang T2 và lấy E lên T1, ta có phương án P2:

| Chuyến | Nhóm hàng | Số kiện | Kg | m³ | Giờ tiếp nhận dự kiến |
|---|---|---:|---:|---:|---|
| T1 | A + B + E | 7 | 560 | 3,7 | 20:15 |
| T2 | C + D | 5 | 290 | 2,2 | 21:45 |
| **Tổng** | | **12** | **850** | **5,9** | |

Phương án điều chỉnh vẫn đạt hạn: A/B trước 20:30; C/D/E trước 22:00. T2 chỉ được xác nhận có đủ nhóm C sau khi PK-C2 được tìm thấy lúc 16:20 và đã hoàn tất kiểm tra, xếp xác nhận trước 17:15. Trước đó, C2 là kiện chưa xác minh vị trí, không được hiển thị như đã xếp T2.

Một chuỗi xử lý hợp lệ trước khi T1 chốt:

1. Ghi sự cố thiếu PK-C2, tạm ngừng chốt nhóm C trên T1.
2. Dỡ PK-C1 khỏi T1, quét xác nhận dỡ và đối chiếu kiện đã về khu chờ. Nếu đã chuyển trách nhiệm cho người vận tải thì phải có bàn giao ngược tương ứng.
3. Hủy hiệu lực giữ chỗ của C trên T1, giữ chỗ C trên T2 theo phương án mới. Giữ riêng cờ sự cố của C2, chưa khẳng định C2 có mặt.
4. Giải phóng giữ chỗ E khỏi T2, điều chuyển hai kiện E đến T1, xác nhận cả hai kiện đã xếp. Tính lại sức chứa của cả hai chuyến.
5. Điều phối duyệt phiên bản mới; kho và người nhận bàn giao đối chiếu T1 có A+B+E, không còn C1. Chốt đúng phiên bản trước 15:45.
6. Khi tìm thấy C2, ghi nhận việc tìm thấy và người bàn giao; xếp đủ C1/C2 lên T2. Chỉ chốt T2 sau khi C và D được xác nhận đầy đủ.

Trong lúc thay đổi, phần tải vừa giải phóng không được cấp cho một người khác dựa trên số liệu cũ. Phương án mới phải trở thành bản có hiệu lực rõ ràng, tránh cửa xuất T1 dùng bản mới nhưng cửa T2 vẫn dùng bản cũ.

Nếu không kịp đưa E lên T1 và hoàn tất xác nhận trước giờ chốt, không sửa bảng kê thành “E đã xếp” cho kịp hệ thống. Có thể để T1 đi A+B nếu đã dỡ C1 hợp lệ; T2 nhận C+D+E sau khi kiểm tra lại: 7 kiện, 410 kg, 2,8 m³, vẫn trong giới hạn 420 kg và 3,0 m³. Phương án dự phòng này ít tận dụng T1 hơn nhưng không chia nhóm và vẫn đạt các hạn theo giả định giờ tiếp nhận ban đầu.

Nếu ngay cả dỡ C1 hoặc đối chiếu chưa kịp hoàn tất, phải giữ bước chốt/xuất phát và báo điều phối quyết định ngoại lệ; không mặc định rằng hoãn T1 vẫn giữ được hạn A/B. Mọi thay đổi giờ tiếp nhận cần được tính lại, và ảnh hưởng cam kết phải được xử lý theo thẩm quyền.

## 8. Tự đối chiếu nhánh giao một phần và COD

Sau khi vận chuyển đến điểm phát, một lần giao OD-D chỉ hoàn tất PK-D1:

| Đối tượng | Kết quả có thể xác nhận |
|---|---|
| PK-D1 | Đã giao, gắn với mã lần giao và bằng chứng người nhận |
| PK-D2, PK-D3 | Chưa giao; ghi kết quả từ chối nhận tại lần giao này và vị trí/người đang giữ thực tế |
| OD-D / WB-D | Giao một phần: 1/3 kiện, chưa hoàn tất toàn bộ |
| COD đã thu trong lần giao | 300.000 đồng |
| Nghĩa vụ COD chưa hoàn tất | 600.000 đồng, chờ giao tiếp hoặc điều chỉnh có căn cứ theo xử lý hàng chưa giao |

Không được đánh dấu cả đơn “đã giao” chỉ vì đã thu tiền cho D1. Cũng không được tự ghi D2/D3 “đã hoàn kho”: từ chối nhận ở một lần giao mới là kết quả của lần đó, còn hoàn về phải có chuỗi bàn giao và tiếp nhận thực tế.

Cần lưu bảng kê COD theo vận đơn, kiện hoặc phân bổ đã được phê duyệt, mã lần giao, số phải thu của lần giao, số thực thu, hình thức thu và chứng từ. Với OD-D, tổng đã thu và phần nghĩa vụ còn lại vẫn là 900.000 đồng, không biến thành 900.000 đồng cho mỗi chuyến hay mỗi lần giao.

Nếu bằng chứng giao chỉ có D1 nhưng bảng kê ghi thực thu 900.000 đồng, đây là chênh lệch phải điều tra. Giữ nguyên bằng chứng gốc, đối chiếu giao dịch thanh toán và người giao; không sửa thành ba kiện đã giao để ép khớp tiền. Nếu thực thu là 300.000 đồng nhưng người giao mới nộp 250.000 đồng, thì 50.000 đồng là chênh lệch nộp tiền cần đối soát, khác với 600.000 đồng nghĩa vụ chưa thu do D2/D3 chưa giao.

## 9. Tiêu chí nghiệm thu cho quy trình chia tải

| Mã | Điều kiện và thao tác | Kết quả cần kiểm tra |
|---|---|---|
| NT-01 | Nạp đúng bộ 12 kiện và sức chứa T1/T2 | Tổng hàng là 850 kg, 5,9 m³; không thể gán hết cho T1 |
| NT-02 | Thử gán A+B+D nguyên nhóm lên T1 | Bị chặn vì 4,3 m³ vượt 4,2 m³ dù 590 kg chưa vượt 680 kg |
| NT-03 | Áp dụng phương án P1 | T1 có đúng 7 mã kiện, 580 kg, 4,1 m³; T2 có đúng 5 mã kiện, 270 kg, 1,8 m³ |
| NT-04 | So sánh P1 và P3 theo thứ tự ưu tiên | P1 được ưu tiên vì không chia đơn; không chọn P3 chỉ vì T1 mang nhiều kg hơn |
| NT-05 | Hai yêu cầu đồng thời giữ PK-C1 cho hai chuyến | Chỉ một yêu cầu có hiệu lực; yêu cầu còn lại nhận thông báo xung đột |
| NT-06 | Gửi lại một sự kiện xếp đã chấp nhận hoặc quét lại cùng kiện cùng chuyến | Số kiện, kg, m³ và nghĩa vụ COD không tăng; nhật ký vẫn truy được lần gửi/quét trùng |
| NT-07 | Còn sự kiện xếp/dỡ chờ đồng bộ | Không được hoàn tất chốt và cho rời kho theo quy tắc tình huống; hiển thị rõ kiện cần xử lý |
| NT-08 | Sự kiện cũ đến sau khi chuyến rời kho | Không ghi đè trạng thái hiện tại chỉ dựa trên thứ tự nhận; dữ liệu mâu thuẫn được mở đối chiếu |
| NT-09 | PK-C2 thiếu trước chốt, chuyển sang phương án A+B+E / C+D | Có chứng cứ dỡ C1, đổi giữ chỗ, xếp đủ E và phiên bản bảng kê mới; không có C1 trên bảng kê cuối T1 |
| NT-10 | E chưa kịp xếp, dùng phương án dự phòng A+B / C+D+E | T1 có 5 kiện, 440 kg, 3,1 m³; T2 có 7 kiện, 410 kg, 2,8 m³; không giả ghi E đã lên T1 |
| NT-11 | Tiếp nhận HUB-B thiếu một kiện so với bảng kê | Ghi nhận thiếu theo mã, giữ được người bàn giao/nhận và mở ngoại lệ; không xác nhận đủ cả vận đơn một cách tự động |
| NT-12 | Giao OD-D chỉ thành công D1, thực thu 300.000 đồng | Đơn giao một phần, còn 2 kiện chưa giao và 600.000 đồng nghĩa vụ chưa hoàn tất; không tự chuyển thành hoàn kho |

Khi nghiệm thu, không chỉ xem con số tổng. Phải đối chiếu được **tập mã kiện** và chuỗi trách nhiệm: hai chuyến cùng có đúng tổng 12 nhưng trùng PK-C1 và thiếu PK-C2 vẫn là sai. Tương tự, tiền COD khớp tổng nhưng gắn nhầm vận đơn hoặc nhầm lần giao vẫn chưa đạt.

## Lỗi thường gặp và cách sửa

| # | Biểu hiện / cách làm sai | Nguyên nhân và hệ quả | Cách sửa cụ thể |
|---|---|---|---|
| 1 | Chuyển đúng 170 kg khỏi T1 rồi kết luận đủ chỗ | Chỉ nhìn tải trọng, bỏ qua 1,7 m³ thiếu; xe vẫn có thể không xếp được | Tính đồng thời kg và m³ của từng nhóm. Sai: A+B+D được vì chỉ 590 kg → Đúng: loại vì 4,3 m³ vượt 4,2 m³. |
| 2 | Đưa C1 đi T1, giữ C2 lại vì thiếu kiện | Nhầm cho phép chia tải với quyền chia mọi vận đơn; vi phạm quy tắc không chia C | Khóa cả nhóm C khi một kiện thiếu; dỡ C1 có xác nhận rồi chuyển cả nhóm sang T2, giữ cờ chưa tìm thấy cho C2. |
| 3 | Chọn P3 chỉ vì T1 chở 610 kg | Đổi mục tiêu sau khi tính; làm tăng số đơn chia chuyến trái thứ tự ưu tiên | Loại phương án vi phạm ràng buộc cứng trước, rồi so số đơn bị chia, cuối cùng mới so kg T1; P1 được ưu tiên hơn P3. |
| 4 | Quét lặp làm số kiện tăng hoặc cùng kiện nằm trên hai bảng kê | Coi mỗi lần quét là một kiện mới; không kiểm tra liên kết đang có hiệu lực | Kiểm tra mã sự kiện và cặp kiện–chuyến; chỉ một giữ chỗ có hiệu lực, lần quét trùng lưu nhật ký nhưng không trừ chỗ lần nữa. |
| 5 | Máy quét hiện thành công ngoại tuyến nên cho xe rời kho | Nhầm thao tác tại thiết bị với xác nhận trung tâm; bảng kê chốt có thể thiếu hoặc xung đột | Hiển thị riêng chờ đồng bộ và đã xác nhận; chặn chốt/xuất khi còn xếp hoặc dỡ chưa được trung tâm xác nhận theo quy tắc bài. |
| 6 | Sửa thẳng C1 từ T1 sang T2 hoặc cho bản ghi nhận muộn ghi đè | Mất bằng chứng dỡ và phiên bản; hai đầu có thể nhận trách nhiệm cho hai tập hàng khác nhau | Dùng chuỗi dỡ → giải phóng → giữ chỗ mới → xếp mới; bản ghi muộn phải kiểm tra quan hệ trước–sau, mâu thuẫn thì đối chiếu người giữ hàng. |
| 7 | Nhân COD theo chuyến, hoặc ghi D2/D3 đã giao để khớp 900.000 đồng | Lẫn vận tải, lần giao và thu tiền; che mất giao một phần hoặc chênh lệch nộp | Chỉ ghi D1 đã giao với bằng chứng tương ứng, thực thu 300.000 đồng; theo dõi riêng 600.000 đồng nghĩa vụ chưa hoàn tất và chênh lệch tiền đã thu nhưng chưa nộp. |

## Bài thực hành

Năm bài dưới đây **độc lập với nhau và với bộ OD-A đến OD-E**. Mỗi bài dùng hàng khô thông thường, hợp pháp; năng lực là phần còn nhận thêm đã được xác nhận. Xe phù hợp từng kiện và phương án xếp thực tế đã được người có trách nhiệm kiểm tra; không suy rộng các số giả định thành giới hạn xe ngoài thực tế.

### Bài 1. Tách điều kiện khối lượng và thể tích

**Đầu vào:** chuyến M1 còn 500 kg và 3,0 m³; M2 còn 200 kg và 1,0 m³. Có sáu kiện K1–K6, mỗi kiện 90 kg và 0,45 m³, thuộc sáu đơn độc lập không COD. Mỗi kiện có thể đi một trong hai chuyến; cả hai chuyến đều kịp hạn. Mục tiêu là chuyển ít kiện nhất sang M2.

**Đầu ra:** tính phần vượt nếu tất cả đi M1; nêu số kiện tối thiểu phải chuyển; lập một bảng phân chuyến theo mã kiện với tổng tải và phần còn trống của mỗi chuyến. Giải thích vì sao phương án đạt mục tiêu.

### Bài 2. Không chia nhóm dù còn chỗ cho một kiện

**Đầu vào:** N1 còn 500 kg và 3,2 m³; N2 còn 180 kg và 1,2 m³. Hai nhóm G và H đã sẵn sàng, lần lượt 200 kg/1,2 m³ và 150 kg/1,1 m³; cả hai phải đi N1 mới kịp hạn. Nhóm J gồm J1/J2, mỗi kiện 75 kg/0,5 m³, không được chia chuyến; đi N2 vẫn kịp hạn. Cả ba nhóm đã được kiểm tra điều kiện xếp và không có COD.

**Đầu ra:** lập phương án khả thi và tính tải dư theo cả hai chiều. Đánh giá đề xuất đưa J1 lên N1 để tận dụng tải, kèm một quy tắc chặn có thể nghiệm thu.

### Bài 3. Chốt tải khi có gửi lại và mất kết nối

**Đầu vào:** Q1 còn 300 kg/2,0 m³, đã giữ chỗ phiên bản 2 cho P1–P4, mỗi kiện 60 kg/0,4 m³. E01/E02/E03 đã được trung tâm chấp nhận xếp lần lượt P1/P2/P3. Thiết bị gửi lại nguyên E02; thiết bị khác tạo E55 cũng quét xếp P2 lên Q1; E04 xếp P4 đang lưu ngoại tuyến, chưa có xác nhận trung tâm. Một yêu cầu giữ chỗ phiên bản 1 của P1 đến muộn, trong khi P1 đang được giữ và đã xếp hợp lệ theo phiên bản 2. Không có sự kiện dỡ hoặc đổi số đo.

**Đầu ra:** viết bảng xử lý cho bốn tình huống đến sau; tính tải đã giữ chỗ và tải xếp được trung tâm xác nhận, quyết định có được chốt Q1 không. Nêu kết quả nếu E04 đồng bộ thành công và không phát sinh xung đột mới.

### Bài 4. Điều chỉnh có bằng chứng trước giờ chốt

**Đầu vào:** R1 còn 600 kg/4,0 m³, chốt 14:00, tiếp nhận đầu đến dự kiến 18:00. R2 còn 400 kg/3,0 m³, chốt 15:00, tiếp nhận dự kiến 20:00. X gồm ba kiện, mỗi kiện 100 kg/0,6 m³, phải nhận trước 18:30 nên bắt buộc đi R1. Y gồm Y1/Y2, mỗi kiện 90 kg/0,7 m³, không chia chuyến; Z gồm Z1/Z2, mỗi kiện 50 kg/0,4 m³, không chia chuyến. Y và Z có hạn tiếp nhận 20:30. Phương án cũ R1=X+Y, R2=Z; Y1 đã xác nhận xếp R1. Lúc 13:50 không tìm thấy Y2; kho xác nhận không tìm kịp trước chốt R1. Y2 được tìm thấy nguyên vẹn lúc 14:20, kịp kiểm tra và xếp trước chốt R2.

**Đầu ra:** đề xuất phương án nếu chuyển Z kịp lên R1, và phương án dự phòng nếu không kịp. Tính tải cả hai chuyến cho mỗi phương án, liệt kê bằng chứng đổi chuyến và điều kiện buộc phải giữ bước chốt/xuất R1. Không được đổi hạn hoặc coi Y2 đã có mặt lúc 13:50.

### Bài 5. Đặc tả nghiệm thu xuyên suốt từ chia tải đến COD

**Đầu vào:** đơn U / vận đơn WU có U1/U2/U3, mỗi kiện 40 kg/0,25 m³, được chia chuyến và giao một phần. COD toàn đơn 900.000 đồng, thỏa thuận thu 300.000 đồng/kiện thực nhận. Phương án S1 nhận U1; S2 nhận U2/U3. S1 còn 80 kg/0,5 m³; S2 còn 100 kg/1,0 m³, cả hai kịp hạn. Sau tiếp nhận và đưa ra phát, lần giao L1 chỉ có bằng chứng giao thành công U1; U2/U3 bị từ chối nhận tại L1, vẫn do nhân viên giao giữ ở điểm phát. Thực thu 300.000 đồng, đã nộp 250.000 đồng. Có đề xuất ghi toàn đơn đã giao và COD 900.000 đồng vì cả ba kiện đã xuất kho.

**Đầu ra:** viết ít nhất năm tiêu chí Given–When–Then bao phủ bảng kê chia tải, quét trùng, trạng thái giao, bằng chứng theo kiện và đối soát tiền. Nêu các tổng theo chuyến, trạng thái ba kiện/đơn và hai khoản tiền còn cần xử lý; giải thích vì sao phải bác đề xuất trên.

<details>
<summary>Đáp án gợi ý Bài thực hành 1–5</summary>

### Đáp án Bài 1

Cả sáu kiện là 540 kg/2,70 m³: vượt M1 40 kg, không vượt thể tích. Ít nhất một kiện phải chuyển vì để nguyên sáu kiện không khả thi; chuyển một kiện đã đủ nên là số tối thiểu.

| Chuyến | Mã kiện | Tổng kg / m³ | Còn kg / m³ |
|---|---|---:|---:|
| M1 | K1, K2, K3, K4, K5 | 450 / 2,25 | 50 / 0,75 |
| M2 | K6 | 90 / 0,45 | 110 / 0,55 |

Có thể đổi K6 với một mã K khác vì dữ kiện từng kiện tương đương, miễn mỗi mã chỉ xuất hiện một lần. Phương án không cần mở đơn hay vận đơn mới chỉ để chia xe.

### Đáp án Bài 2

G+H chiếm 350 kg/2,3 m³ trên N1; còn 150 kg/0,9 m³. Cả J cần 150 kg/1,0 m³ nên không vừa N1 dù vừa đúng kg. Phân N1=G+H, N2=J1+J2: N2 dùng 150 kg/1,0 m³, còn 30 kg/0,2 m³. Đưa riêng J1 lên N1 tuy vừa chỗ nhưng vi phạm không chia J.

Tiêu chí chặn: **Given** J không chia chuyến và J2 được phân N2, **When** điều phối gán J1 cho N1, **Then** từ chối thay đổi có hiệu lực, nêu nhóm J phải cùng chuyến; không tạo hai bảng kê có hiệu lực trước khi một thay đổi toàn nhóm được duyệt. Ràng buộc nhóm là điều kiện cứng, không phải ưu tiên có thể bỏ để lấp chỗ.

### Đáp án Bài 3

| Tình huống | Xử lý | Tác động lên tải đã xác nhận |
|---|---|---|
| Gửi lại E02 | Trả kết quả đã xử lý cho cùng mã sự kiện | Không tăng |
| E55 quét lại P2 | Lưu dấu lần quét trùng, báo P2 đã xếp trên Q1 | Không tăng |
| E04 ngoại tuyến | Giữ trạng thái chờ đồng bộ, không coi đã xác nhận trung tâm | Chưa tăng |
| Yêu cầu giữ chỗ P1 phiên bản 1 đến muộn | Không áp phiên bản cũ lên phương án 2; ghi lý do xử lý và giữ lịch sử | Không đổi trạng thái xếp P1 |

Tải **đã giữ chỗ** là 4 kiện, 240 kg/1,6 m³; tải **xếp xác nhận trung tâm** là 3 kiện, 180 kg/1,2 m³. Không được chốt vì E04 còn chờ đồng bộ và tập phân chuyến chưa khớp tập đã xếp. Khi E04 được chấp nhận hợp lệ, tải xác nhận thành 4 kiện, 240 kg/1,6 m³; còn 60 kg/0,4 m³ theo phần năng lực bài cho. Chỉ tiếp tục chốt sau khi kiểm đếm, bàn giao và các điều kiện khác cũng đạt; đồng bộ đủ không tự thay thế bàn giao.

### Đáp án Bài 4

| Phương án | R1: nhóm; kg / m³; còn kg / m³ | R2: nhóm; kg / m³; còn kg / m³ |
|---|---|---|
| Z kịp chuyển trước chốt | X+Z; 400 / 2,6; 200 / 1,4 | Y; 180 / 1,4; 220 / 1,6 |
| Z không kịp chuyển | X; 300 / 1,8; 300 / 2,2 | Y+Z; 280 / 2,2; 120 / 0,8 |

Hai phương án đều có tổng 7 kiện, 580 kg/4,0 m³ và không chia nhóm. X dự kiến nhận 18:00, Y/Z đi R2 dự kiến nhận 20:00 vẫn trước hạn; Z đi R1 càng sớm hơn. Không thể cho Y1 đi R1 một mình dù Y2 sẽ được tìm thấy sau.

Phải ghi sự cố Y2; xác nhận dỡ Y1 khỏi R1 và vị trí/người giữ; bàn giao ngược nếu trách nhiệm đã chuyển; giải phóng giữ chỗ Y trên R1, giữ chỗ Y trên R2 nhưng Y2 vẫn mang cờ chưa tìm thấy. Nếu chuyển Z thì giải phóng giữ chỗ R2, quét xếp đủ Z lên R1; lưu phiên bản mới, tính lại tải và đối chiếu bảng kê với hai bên bàn giao trước 14:00. Sau 14:20, xác minh Y2 rồi mới xác nhận xếp đủ Y trên R2 trước 15:00.

Nếu không kịp chuyển Z nhưng đã dỡ Y1 và đối chiếu R1 hợp lệ, dùng phương án dự phòng. Nếu chưa chứng minh đã dỡ Y1 hoặc còn sự kiện xếp/dỡ chờ đồng bộ thì giữ bước chốt/xuất R1, báo điều phối và tính lại tác động đến hạn X nếu giờ chạy thay đổi; không ghi khống Y1 đã dỡ hay Z đã xếp để đạt giờ chốt.

### Đáp án Bài 5

S1 có một kiện, 40 kg/0,25 m³, còn 40 kg/0,25 m³. S2 có hai kiện, 80 kg/0,5 m³, còn 20 kg/0,5 m³. Tổng ba mã khác nhau là 120 kg/0,75 m³; chia chuyến không làm tăng 900.000 đồng nghĩa vụ COD.

| # | Given | When | Then |
|---|---|---|---|
| 1 | U được phép chia chuyến, có đúng U1/U2/U3 | Chốt phương án S1/S2 | S1 chỉ có U1, S2 chỉ có U2/U3, mỗi mã một liên kết có hiệu lực và tải không vượt phần còn trống |
| 2 | U1 đã xác nhận xếp S1 | Gửi lại sự kiện hoặc quét xếp U1 lần nữa lên S1 | Không tăng số kiện, kg, m³ hoặc COD; vẫn truy được lần gửi/quét trùng |
| 3 | Hàng mới xuất kho, chưa có bằng chứng giao | Tổng hợp trạng thái đơn và thu hộ | Chỉ xác nhận vận tải theo bằng chứng, không ghi đã giao khách hoặc đã thu 900.000 đồng |
| 4 | L1 có bằng chứng giao U1, U2/U3 bị từ chối và còn do nhân viên giao giữ | Ghi kết quả L1 | U1 đã giao; U2/U3 chưa giao, lưu kết quả từ chối và người/vị trí giữ; U/WU giao một phần 1/3, không tự ghi hoàn kho |
| 5 | Mức thu là 300.000 đồng/kiện thực nhận, chỉ U1 được giao | Ghi bảng kê thực thu L1 | Thực thu 300.000 đồng; nghĩa vụ chưa hoàn tất 600.000 đồng gắn U2/U3, không nhân COD theo chuyến |
| 6 | Đã thu 300.000 đồng, chứng từ nộp chỉ 250.000 đồng | Đối soát tiền nhân viên giao | Ghi chênh lệch chưa nộp 50.000 đồng riêng, giữ chứng từ và giao người xử lý; không cộng thành tiền khách còn phải trả cho U2/U3 |

Đề xuất đánh dấu cả đơn đã giao và thu 900.000 đồng phải bị bác vì bằng chứng xuất kho không chứng minh giao khách hay nhận tiền. Hai khoản còn cần xử lý là 600.000 đồng nghĩa vụ chưa hoàn tất do hai kiện chưa giao và 50.000 đồng chênh lệch nộp từ tiền đã thu; chúng có nguyên nhân và bên chịu trách nhiệm khác nhau.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao số kg còn trống không đủ để kết luận một nhóm kiện có thể được xếp thêm lên chuyến chính?
2. Cho phép các kiện đi hai chuyến có tự cho phép người nhận nhận và trả COD từng phần không? Vì sao?
3. Bảng phân chuyến và bảng kê bàn giao đã chốt chứng minh hai điều gì khác nhau?
4. Vì sao cần giữ cả thời điểm phát sinh và thời điểm hệ thống nhận sự kiện quét mã?
5. Nếu hai chuyến cộng lại có đúng tổng số kiện dự kiến, vì sao vẫn phải đối chiếu từng mã kiện?
6. Vì sao tiền khách chưa trả cho phần hàng chưa giao phải tách khỏi tiền nhân viên đã thu nhưng chưa nộp đủ?

<details>
<summary>Đáp án gợi ý Câu hỏi tự kiểm tra 1–6</summary>

1. **Kg chỉ là một chiều sức chứa.** Nhóm có thể vượt m³, không vừa cửa/vị trí xếp, không được chồng hoặc làm phân bố tải không phù hợp; phải đồng thời đạt số đo và kiểm tra xếp thực tế, không bù thiếu m³ bằng kg dư.
2. **Không.** Chia chuyến là quyết định ở chặng vận tải; giao một phần và mức thu tương ứng phải có thỏa thuận riêng với khách. Nếu không được giao một phần, điểm phát phải tập hợp đủ kiện trước khi giao theo quy tắc đơn.
3. **Bảng phân chuyến thể hiện kế hoạch và giữ chỗ, bảng kê bàn giao ghi tập hàng đã được hai bên đối chiếu nhận trách nhiệm theo phiên bản cuối.** Quét và xác nhận thực tế là cầu nối; một kiện mới nằm trên kế hoạch không tự là kiện đã xếp.
4. **Hai thời điểm giúp nhận diện truyền trễ, đặc biệt khi mất kết nối.** Trạng thái không thể áp theo bản đến sau thắng; còn phải kiểm tra mã sự kiện, phiên bản và quan hệ trước–sau, tránh đưa kiện từ đã rời kho về giữ chỗ.
5. **Tổng đúng vẫn có thể trùng một mã và thiếu một mã khác.** Chỉ đối chiếu tập mã, liên kết có hiệu lực và bằng chứng vật lý mới xác nhận mỗi kiện được giao đúng một lần cho đúng chuyến.
6. **Đó là hai nghĩa vụ khác nhau.** Phần hàng chưa giao liên quan kết quả giao và thỏa thuận thu với khách; tiền đã thu nhưng chưa nộp là đối soát với người giữ tiền. Gộp chúng làm sai số phải thu và che mất trách nhiệm xử lý chênh lệch.

</details>

## Checklist nghiệm thu

- [ ] Đối chiếu đủ mã đơn, vận đơn, kiện và chuyến; mỗi kiện chỉ có một phân chuyến có hiệu lực tại một thời điểm.
- [ ] Tính tổng kg và m³ từ số đo sau đóng gói, truy được phiên bản số đo và phần năng lực còn nhận thêm đã được duyệt.
- [ ] Kiểm tra cả hai giới hạn và điều kiện xếp thực tế; không dùng kg dư để bỏ qua thiếu m³ hoặc điều kiện chằng giữ.
- [ ] Ràng buộc không chia chuyến được kiểm tra trên toàn bộ tập kiện của nhóm, kể cả một kiện đang mất dấu vị trí.
- [ ] Giờ hoàn tất tiếp nhận dự kiến của từng nhóm không vượt hạn; khi đổi giờ chạy phải tính lại thay vì giữ kết luận cũ.
- [ ] So sánh phương án đúng thứ tự ưu tiên: ràng buộc cứng, không chia đơn rồi mới kg T1 trong tình huống mẫu.
- [ ] Tập mã phân chuyến, xếp xác nhận và thực tế bàn giao khớp phiên bản chốt; chênh lệch có hồ sơ xử lý trước xuất phát.
- [ ] Mọi đổi chuyến sau xếp có xác nhận dỡ, người/vị trí giữ, giải phóng chỗ cũ và xác nhận xếp mới; không sửa đè mất lịch sử.
- [ ] Gửi lại sự kiện, quét trùng hoặc giữ chỗ đồng thời không làm tăng tải hay tạo hai quyền vận chuyển cùng kiện.
- [ ] Chốt/xuất bị chặn khi còn xếp/dỡ chờ đồng bộ theo quy tắc bài; sự kiện trễ không tự đảo trạng thái hoặc thay bảng kê đã bàn giao.
- [ ] Kết quả giao theo từng kiện gắn với mã lần giao và bằng chứng; giao một phần không tự thành giao đủ hay hoàn kho.
- [ ] Tổng nghĩa vụ COD không đổi do chia chuyến; bảng kê tách số phải thu, thực thu, đã nộp, phần chưa thu và chênh lệch nộp tiền.

## Kết luận

Chia tải tốt là một phương án khả thi và kiểm chứng được, không nhất thiết là chuyến chính có kg cao nhất. Với dữ kiện ban đầu, A+B+C đi T1 và D+E đi T2 đáp ứng sức chứa, hạn tiếp nhận và ưu tiên không chia đơn. Khi thực tế thay đổi, phải thay cả liên kết kiện–chuyến, năng lực đã giữ và bằng chứng bàn giao theo cùng một phiên bản; không chỉ sửa tên chuyến trên màn hình.

Ba câu hỏi cần trả lời ở mọi lần chốt: **kiện nào thực sự ở đâu, ai đang chịu trách nhiệm và bằng chứng nào cho phép xác nhận trạng thái đó?** Đơn hàng, vận đơn, lần giao và COD được theo dõi tiếp từ các bằng chứng này, không được suy ra rằng hàng đã giao hoặc tiền đã thu chỉ vì đã hoàn tất xếp tải.

## Tài liệu tham khảo

1. [IMO/ILO/UNECE — Code of Practice for Packing of Cargo Transport Units (CTU Code)](https://unece.org/)
   Tra cứu theo tên tài liệu tại cổng UNECE về lựa chọn đơn vị vận tải, phân bố, xếp và chằng giữ hàng; dùng để kiểm tra vì sao tổng kg/m³ chỉ là điều kiện cần, không thay thế đánh giá xếp thực tế.
2. [GS1 General Specifications](https://www.gs1.org/)
   Tra cứu chuẩn nhận dạng đơn vị logistics, SSCC và nhãn logistics để thiết kế mã và đối chiếu từng đơn vị vật lý; mã PK trong bài chỉ là mã giả định, không mặc định là SSCC hợp chuẩn.
3. [GS1 — EPCIS and Core Business Vocabulary (CBV)](https://ref.gs1.org/)
   Tra cứu các tiêu chuẩn EPCIS và CBV trong kho tham chiếu chính thức về sự kiện, đối tượng, thời gian, địa điểm và bước nghiệp vụ, làm cơ sở mô tả lịch sử xếp/dỡ và bàn giao có thể truy vết.

Các liên kết trên dẫn tới cổng chính thức để tra theo đúng tên tài liệu. Thứ tự ưu tiên P1/P3, ngưỡng tải, hạn tiếp nhận, điều kiện chốt khi mất kết nối và cách thu COD trong bài là quy tắc giả định của tình huống, không phải yêu cầu được suy ra từ các tài liệu tham khảo.
