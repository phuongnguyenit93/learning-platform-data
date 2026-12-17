# Lập danh sách giả định và bằng chứng cần kiểm tra

> **Chương:** Kế hoạch phân tích  
> **Học phần:** DATA_ANALYTICS — chuyển câu hỏi kinh doanh thành kế hoạch phân tích dữ liệu; dùng Python hoặc R để khám phá dữ liệu, kiểm định giả thuyết, phân tích thử nghiệm, phân khúc và dự báo, từ đó đưa ra khuyến nghị có căn cứ.  
> **Kết quả học tập:** tự lập được danh sách giả định có thứ tự ưu tiên, xác định bằng chứng ủng hộ/phản bác, chọn phép kiểm tra và biết khi nào cần dừng để sửa dữ liệu.

## 1. Vì sao kế hoạch phân tích cần một danh sách giả định?

Một yêu cầu như “Vì sao tỷ lệ giao hàng đúng hẹn giảm?” nghe có vẻ chỉ cần so sánh hai con số. Tuy nhiên, trước khi tính toán, người phân tích đã ngầm chấp nhận nhiều điều: “đúng hẹn” có cùng định nghĩa ở hai kỳ, các bản ghi giao hàng đầy đủ, mã đơn không bị nhân đôi sau khi nối bảng, giờ giao không sai múi giờ, và hai nhóm đơn có thể so sánh.

**Giả định** là điều ta tạm xem là đúng để triển khai phân tích nhưng **chưa được xác minh đầy đủ**. **Bằng chứng** là dữ liệu, tài liệu hoặc kết quả quan sát có thể làm giả định ấy đáng tin hơn hay yếu đi. **Giả thuyết giải thích** là dự đoán cụ thể về nguyên nhân hoặc cơ chế; giả thuyết cũng phải có bằng chứng để kiểm tra. Cần phân biệt:

| Loại phát biểu | Ví dụ | Cần làm gì? |
|:--|:--|:--|
| Giả định về dữ liệu | Mỗi mã đơn chỉ xuất hiện một lần trong bảng đơn hàng đã chuẩn hóa. | Đếm trùng, đối chiếu khóa và quy tắc nối. |
| Giả định về chỉ số | “Đúng hẹn” là giao không muộn hơn thời điểm đã hứa khi khách đặt. | Chốt định nghĩa với nghiệp vụ và kiểm tra lịch sử thay đổi thời hạn hứa. |
| Giả thuyết về nguyên nhân | Thiếu năng lực giao tại Hà Nội khiến đơn đến trễ nhiều hơn. | Kiểm tra mức tải, lịch làm việc, tốc độ giao và các giải thích cạnh tranh. |
| Kết luận có bằng chứng | Tỷ lệ giao đúng hẹn tại Hà Nội giảm trong dữ liệu được kiểm tra. | Nêu mức giảm, phạm vi, giới hạn và độ bất định. |

Mục đích không phải viết thật nhiều giả định mà là tạo **danh sách có thể hành động**: giả định quan trọng nhất cần được kiểm tra bằng dữ liệu nào, bởi ai, với tiêu chí nào và nếu sai thì phải thay đổi kết luận hoặc phương pháp ra sao.

## 2. Tình huống minh họa: giao hàng đúng hẹn

Giả sử một nền tảng thương mại điện tử đặt câu hỏi: **“Tỷ lệ đơn giao đúng hẹn có giảm trong tháng 8/2026 so với tháng 7/2026 không, mức giảm nằm ở đâu, và cần kiểm tra nguyên nhân nào trước?”**

Đây là **dữ liệu giả định dành cho học tập**, không phải báo cáo thực tế của bất kỳ doanh nghiệp nào.

Trong ví dụ, quy ước đo lường dự kiến như sau:

- **Đơn vị quan sát:** một đơn hàng đã giao, nhận diện bằng `order_id` duy nhất. Bản ghi sự kiện vận chuyển có thể có nhiều dòng cho cùng đơn.
- **Mẫu số:** số đơn có trạng thái giao thành công với `delivered_at` thuộc tháng báo cáo; không bao gồm đơn chưa giao, hoàn hoặc hủy. Vì vậy đây là **tỷ lệ đúng hẹn trong các đơn đã giao**, không phải tỷ lệ đáp ứng đúng hẹn của *toàn bộ đơn đặt*.
- **Tử số:** số đơn trong mẫu số có `delivered_at <= promised_at`, trong đó `promised_at` là thời điểm hứa với khách **tại lúc đặt hàng**, được lưu lịch sử.
- **Kỳ:** 01–31/07/2026 và 01–31/08/2026 theo giờ Việt Nam (`Asia/Ho_Chi_Minh`); dùng cùng thời điểm chốt dữ liệu là cuối ngày 07/09/2026 để tránh mỗi bảng một phiên bản.
- **Chỉ số:** `tỷ lệ giao đúng hẹn = số đơn giao đúng hẹn / số đơn đã giao hợp lệ × 100%`.

| Tháng giao hàng | Khu vực | Đơn đã giao hợp lệ | Đơn đúng hẹn | Tỷ lệ đúng hẹn |
|:--|:--|--:|--:|--:|
| 07/2026 | TP. Hồ Chí Minh | 1.200 | 1.140 | 95,0% |
| 07/2026 | Hà Nội | 800 | 700 | 87,5% |
| **07/2026** | **Tổng** | **2.000** | **1.840** | **92,0%** |
| 08/2026 | TP. Hồ Chí Minh | 1.500 | 1.350 | 90,0% |
| 08/2026 | Hà Nội | 1.000 | 725 | 72,5% |
| **08/2026** | **Tổng** | **2.500** | **2.075** | **83,0%** |

Nếu số liệu và định nghĩa được xác thực, mức giảm tổng là **9,0 điểm phần trăm** (92,0% xuống 83,0%). Tỷ trọng đơn theo khu vực vẫn là **60% TP. Hồ Chí Minh / 40% Hà Nội** ở cả hai tháng. Tỷ lệ trong từng khu vực đều giảm, đặc biệt Hà Nội giảm **15,0 điểm phần trăm**. Các con số này giúp **xếp thứ tự câu hỏi điều tra**, nhưng chưa chứng minh một nguyên nhân cụ thể.

## 3. Lập “sổ giả định” gắn với bằng chứng

Mỗi dòng trong sổ cần ít nhất: **mã**, **phát biểu có thể kiểm tra**, **bằng chứng cần thu thập**, **phương pháp/tiêu chí xác minh**, **ưu tiên**, **trạng thái** và **hành động nếu giả định sai**. Khuyến nghị ghi thêm nguồn dữ liệu, người phụ trách và ngày kiểm tra khi triển khai thực tế.

| Mã | Giả định cần xác thực | Bằng chứng và phép kiểm tra | Nếu không đạt | Ưu tiên |
|:--|:--|:--|:--|:--:|
| **A01** | Định nghĩa “đúng hẹn” không đổi giữa hai tháng. | Tra chính sách SLA, phiên bản logic KPI và lịch sử `promised_at` tại lúc đặt hàng; kiểm tra có đổi quy tắc hứa giờ hay không. | Phân kỳ hoặc chuẩn hóa lại định nghĩa trước khi so sánh. | P0 |
| **A02** | Tập đơn đã giao đầy đủ, cùng quy tắc chốt dữ liệu. | Đối chiếu số đơn giao thành công theo tháng với hệ thống vận hành; xem thời gian cập nhật cuối và sự kiện đến muộn. | Sửa phạm vi/chốt lại dữ liệu, chưa diễn giải mức giảm. | P0 |
| **A03** | Mỗi `order_id` được tính đúng một lần. | Kiểm tra `COUNT(*)` và `COUNT(DISTINCT order_id)` sau khi nối bảng sự kiện; kiểm tra quan hệ 1–n. | Gộp sự kiện về cấp đơn trước khi tính KPI. | P0 |
| **A04** | `delivered_at`, `promised_at` đủ và cùng chuẩn thời gian. | Tỷ lệ giá trị thiếu, timestamp bất hợp lý, múi giờ gốc; đối chiếu mẫu với log giao thực tế. | Sửa lỗi thời gian; công bố phạm vi thiếu trước khi ước lượng. | P0 |
| **A05** | Cách gán khu vực ổn định và so sánh được. | Kiểm tra từ điển khu vực, thay đổi địa giới/hệ thống gán và tỷ lệ khu vực “không rõ”. | Dùng hệ phân loại chung hoặc phân tích ở cấp ổn định hơn. | P1 |
| **A06** | Mức tải hoặc năng lực giao tại Hà Nội có thay đổi đáng kể. | Đơn cần xử lý/người giao/ca làm, tồn đọng, thời gian qua từng chặng; xem diễn biến theo tuần. | Giảm ưu tiên giả thuyết thiếu năng lực nếu tải không tăng. | P1 |
| **A07** | Cơ cấu hãng vận chuyển, loại hàng hoặc khu vực nhỏ không giải thích hết mức giảm. | Tỷ trọng đơn và tỷ lệ đúng hẹn theo hãng, quận/huyện, loại hàng; chuẩn hóa cơ cấu giữa hai tháng. | Phân tích sâu nhóm có thay đổi cơ cấu trước khi quy nguyên nhân cho vận hành. | P1 |
| **A08** | Không có sự kiện vận hành lớn trùng thời điểm gây sai lệch so sánh. | Lịch khuyến mãi, ngừng kho, thay đổi quy trình, điều kiện thời tiết/đường sá nếu có chứng cứ; lập dòng thời gian. | Đưa các sự kiện vào giải thích thay thế và thiết kế so sánh. | P2 |
| **A09** | Mẫu các đơn đã giao đủ đại diện cho điều cần ra quyết định. | So sánh lượng đơn chưa giao, hủy, tồn đọng theo tháng; hỏi rõ doanh nghiệp muốn KPI cho đơn đặt hay đơn đã giao. | Đổi hoặc bổ sung mẫu số/KPI; nêu sai lệch lựa chọn mẫu. | P0 |

**P0** là giả định có thể khiến kết quả cơ bản sai hoặc hiểu sai câu hỏi nếu không đạt. **P1** là giả định ảnh hưởng mạnh đến cách giải thích và phân nhóm. **P2** là yếu tố bối cảnh cần kiểm tra khi có tín hiệu. Các mức ưu tiên chỉ là khởi đầu; cần điều chỉnh theo rủi ro và quyết định kinh doanh.

Ngay khi lập bảng, **chưa đánh dấu “đã xác nhận”** chỉ vì dữ liệu minh họa cho ra một tỷ lệ hợp lý. Một con số có vẻ đúng vẫn có thể được tính trên định nghĩa, thời gian hoặc mẫu số sai.

### 3.1. Phân biệt bằng chứng ủng hộ với bằng chứng có thể bác bỏ

Một giả định mạnh phải có cả **dấu hiệu mong đợi nếu đúng** và **dấu hiệu làm nó yếu đi**. Chẳng hạn với A06:

- **Ủng hộ:** cùng giai đoạn tỷ lệ đúng hẹn ở Hà Nội giảm, số đơn giao/người mỗi ca tăng, thời gian chờ nhận hàng tại kho kéo dài, trong khi dữ liệu đo lường ổn định.
- **Làm yếu đi:** năng lực và tải không thay đổi, tỷ lệ trễ chỉ tăng ở một phiên bản tracking hoặc một hãng vận chuyển có lỗi đồng bộ timestamp.
- **Chưa đủ để khẳng định nhân quả:** tải và trễ cùng tăng có thể do một biến thứ ba như thay đổi nhóm sản phẩm, phân tuyến hoặc chương trình khuyến mãi. Cần thêm so sánh phù hợp hoặc thử nghiệm/quasi-experiment khi có điều kiện.

## 4. Chọn đúng loại bằng chứng và nguồn dữ liệu

| Mục đích kiểm tra | Dữ liệu cần và hạt dữ liệu (*grain*) | Cách dùng |
|:--|:--|:--|
| Xác thực KPI | `orders`: mỗi `order_id` một dòng, trạng thái cuối; `delivery_promises`: một giá trị hứa **gốc** trên mỗi đơn. | Kiểm tra định nghĩa, tính đầy đủ, logic timestamp và số lượng. |
| Diễn giải quy trình | `shipment_events`: nhiều sự kiện theo `order_id`, loại sự kiện, thời điểm, điểm chuyển giao. | Xác định chặng tạo ra độ trễ; chuẩn hóa về cấp đơn trước khi nối. |
| Kiểm tra năng lực | Bảng ca làm, số nhân sự, năng lực theo kho/khu vực/ngày. | Đối chiếu tải và năng lực theo cùng phạm vi thời gian, khu vực. |
| Kiểm tra cơ cấu | Mã hãng giao, loại sản phẩm, khu vực, ngày, kênh bán. | Phân đoạn và so sánh cơ cấu để tránh suy sai từ số tổng. |
| Bối cảnh/định nghĩa | Tài liệu SLA, lịch phát hành hệ thống, lịch khuyến mãi, nhật ký sự cố. | Xác định thời điểm thay đổi và tính hợp lệ của phép so sánh. |

Không phải nguồn nào cũng mạnh như nhau. Ví dụ, dashboard tổng hợp rất tiện để phát hiện vấn đề, nhưng **dữ liệu đơn cấp bản ghi và nhật ký nghiệp vụ** thường cần thiết để xác minh cơ chế tạo ra chỉ số. Một lời kể từ bộ phận vận hành là gợi ý điều tra hữu ích, chưa đủ thay cho việc kiểm tra dấu vết dữ liệu.

Nên lưu **nguồn gốc bằng chứng**: tên bảng hoặc tài liệu, phiên bản truy xuất, thời điểm chốt, bộ lọc, người xác nhận, số dòng/kết quả kiểm tra. Với dữ liệu khách hàng, chỉ thu thập trường cần dùng và tuân thủ quyền truy cập đã cấp.

## 5. Thiết kế phép kiểm tra trước khi xem kết quả

Một kế hoạch khả thi cần nêu **tiêu chí đạt/không đạt**, không dừng ở câu “sẽ kiểm tra dữ liệu”. Chẳng hạn, nhóm có thể thương lượng trước một số ngưỡng **minh họa** dưới đây (chúng không phải tiêu chuẩn áp dụng cho mọi doanh nghiệp):

| Kiểm tra | Tiêu chí thử nghiệm có thể dùng | Xử lý nếu không đạt |
|:--|:--|:--|
| Đơn trùng sau khi chuẩn hóa | `0` mã `order_id` trùng trong bảng cấp đơn. | Kiểm tra khóa, phiên bản cập nhật và phép nối gây nổ dòng. |
| Thiếu timestamp cần cho KPI | `0%` bản ghi trong tập tính KPI thiếu `delivered_at` hoặc `promised_at`; nếu thực tế có thiếu, báo tỷ lệ và nguyên nhân. | Không âm thầm loại bỏ: đo ảnh hưởng và quyết định phạm vi hoặc phương pháp xử lý. |
| Sai khác tổng số đơn giữa hai hệ thống | Dưới `0,5%` sau khi đã thống nhất định nghĩa và thời điểm chốt. | Đối chiếu theo ngày, trạng thái và nguồn cập nhật. |
| Thay đổi định nghĩa SLA | Không có thay đổi không được tính tới trong hai tháng. | Tái lập KPI theo định nghĩa chung hoặc báo cáo tách giai đoạn. |
| Độ phủ phân nhóm khu vực | Dưới `1%` đơn có khu vực không xác định, hoặc phân tích riêng nhóm thiếu. | Kiểm tra chênh lệch thiếu theo tháng trước khi so sánh từng vùng. |

Các ngưỡng phải được thống nhất theo chi phí sai số, quy mô dữ liệu và yêu cầu ra quyết định. Nếu tỷ lệ thiếu thông tin tại Hà Nội tăng mạnh trong tháng 8, việc chỉ phân tích các dòng “đủ dữ liệu” có thể gây **thiên lệch**, kể cả tỷ lệ thiếu chung có vẻ nhỏ.

### Phương pháp kiểm tra theo thứ tự

1. **Chốt câu hỏi và phạm vi:** Ai dùng kết quả, KPI nào, kỳ nào, sự khác biệt bao nhiêu mới dẫn đến hành động?
2. **Đối soát P0:** xác nhận định nghĩa, khóa và cấp độ dữ liệu, timestamp, múi giờ, độ đầy đủ, mẫu số và thời điểm chốt.
3. **Tái lập số gốc:** tính lại số đơn và tỷ lệ theo tháng/khu vực; kiểm tra rằng tổng khu vực khớp tổng toàn hệ thống.
4. **Kiểm tra giải thích cạnh tranh:** so sánh năng lực, hãng vận chuyển, loại hàng, khu vực nhỏ, thay đổi SLA và sự cố; chủ động tìm bằng chứng **phản bác** giả thuyết yêu thích.
5. **Ước lượng độ bất định:** nếu suy luận vượt phạm vi dữ liệu quan sát, xác định tổng thể mục tiêu, tính phụ thuộc của đơn, khoảng tin cậy và thiết kế kiểm định phù hợp. Không gọi chênh lệch thống kê là bằng chứng nhân quả.
6. **Ghi quyết định:** lưu điều đã xác nhận, chưa xác nhận, giới hạn và hành động tiếp theo; phân công người chịu trách nhiệm từng giả định trọng yếu.

## 6. Kiểm tra số học minh họa bằng Python

Đoạn mã dưới chỉ **tái lập số từ bảng tổng hợp giả định**, chưa kiểm chứng dữ liệu nguồn, nguyên nhân hay độ độc lập giữa các đơn. Nó minh họa cách tạo phép đối chiếu tối thiểu trước khi phân tích sâu.

```python
from collections import defaultdict

# tháng, khu vực, số đơn đã giao, số đơn đúng hẹn
rows = [
    ("2026-07", "TP. Hồ Chí Minh", 1_200, 1_140),
    ("2026-07", "Hà Nội", 800, 700),
    ("2026-08", "TP. Hồ Chí Minh", 1_500, 1_350),
    ("2026-08", "Hà Nội", 1_000, 725),
]

totals = defaultdict(lambda: {"delivered": 0, "on_time": 0})
for month, region, delivered, on_time in rows:
    assert 0 <= on_time <= delivered
    totals[month]["delivered"] += delivered
    totals[month]["on_time"] += on_time
    print(f"{month} | {region}: {100 * on_time / delivered:.1f}%")

rates = {}
for month in sorted(totals):
    delivered = totals[month]["delivered"]
    on_time = totals[month]["on_time"]
    rates[month] = 100 * on_time / delivered
    print(f"{month}: {on_time}/{delivered} = {rates[month]:.1f}%")

change_pp = rates["2026-08"] - rates["2026-07"]
print(f"Chênh lệch: {change_pp:+.1f} điểm phần trăm")
# Kỳ vọng: 92.0%; 83.0%; -9.0 điểm phần trăm
```

Trong phân tích thật, Python/pandas hoặc R có thể thực hiện các phép kiểm tra `order_id` trùng, tỷ lệ timestamp thiếu, phân bố thời gian nhận sự kiện, đối soát tổng và thống kê theo nhóm. Tuy nhiên, **mã chạy ra đúng số chưa đủ để xác nhận các giả định đầu vào**: phải kiểm tra bằng chứng nguồn tương ứng trong sổ.

## 7. Chuyển sổ giả định thành kế hoạch công việc

Mỗi giả định trọng yếu nên có trạng thái rõ ràng: `Chưa kiểm`, `Đang kiểm`, `Được hỗ trợ`, `Bị bác bỏ` hoặc `Chưa đủ bằng chứng`. Tránh dùng `Đúng`/`Sai` tuyệt đối cho giả thuyết nguyên nhân khi dữ liệu chỉ mang tính quan sát.

Ví dụ kế hoạch bàn giao sau khi xác nhận quyền truy cập dữ liệu:

| Thứ tự | Nhóm phụ trách dự kiến | Kết quả phải bàn giao | Điều kiện để bước tiếp theo đáng tin |
|--:|:--|:--|:--|
| 1 | Người sở hữu chỉ số + phân tích | Định nghĩa KPI, khoảng thời gian, quy tắc xử lý hoàn/hủy, lịch sử SLA. | Hai tháng dùng cùng định nghĩa hoặc đã có cách chuẩn hóa minh bạch. |
| 2 | Kỹ sư dữ liệu + phân tích | Báo cáo trùng, thiếu, sai thời gian và bảng đối soát tổng đơn. | Các vấn đề P0 được xử lý hoặc nêu rõ ảnh hưởng đến kết quả. |
| 3 | Phân tích + vận hành giao hàng | Bảng phân rã theo khu vực/hãng/ngày, dòng thời gian tải và sự cố. | Từng giả thuyết có dấu hiệu ủng hộ và phản bác được ghi lại. |
| 4 | Chủ quyết định kinh doanh + phân tích | Khuyến nghị có điều kiện, rủi ro, phép kiểm chứng tiếp theo, chỉ số theo dõi. | Không vượt quá mức suy luận mà bằng chứng cho phép. |

**Mẫu một dòng cập nhật trong sổ giả định:**

> `A03 | Bảng đơn cấp đơn không có mã trùng | Nguồn: orders + shipment_events | Người phụ trách: Data | Kiểm tra: COUNT DISTINCT theo order_id sau khi chuẩn hóa | Trạng thái: Chưa kiểm | Nếu sai: sửa phép nối, tính lại KPI | Ngày dự kiến: [điền khi lập kế hoạch]`

Đây là mẫu **chưa thực thi**, không phải xác nhận rằng truy vấn, nguồn hay người phụ trách đã được kiểm chứng.

## 8. Bài tập áp dụng và tự đối chiếu

**Bài tập:** Với tình huống trên, hãy thêm **hai giả định** chưa trùng A01–A09: một giả định về **khả năng so sánh giữa các nhóm**, một giả định về **cách đo tác động của biện pháp cải thiện**. Với mỗi giả định, ghi (1) bằng chứng cần có, (2) dấu hiệu phản bác, (3) việc sẽ làm nếu giả định không được hỗ trợ và (4) mức ưu tiên P0/P1/P2 cùng lý do.

**Gợi ý tự đối chiếu** (chỉ là phương án mẫu):

- **A10 — Có thể so sánh nhóm đơn từ các kho khác nhau sau khi kiểm soát đặc điểm đơn.** Cần phân bố khoảng cách, khối lượng, tuyến đường, khung giờ và loại dịch vụ theo kho; nếu hai kho nhận loại đơn hoàn toàn khác nhau hoặc không có nhóm tương đồng thì so sánh tỷ lệ thô không đủ kết luận kho nào hoạt động tốt hơn. Ưu tiên P1 khi cần chọn kho can thiệp.
- **A11 — Có thể quy thay đổi đúng hẹn cho một quy trình mới.** Muốn đánh giá tác động, cần lịch áp dụng, nhóm được và chưa được áp dụng, KPI trước/sau, yếu tố gây nhiễu và phương pháp so sánh đáng tin. Nếu áp dụng đồng thời ở mọi nơi đúng dịp khuyến mãi lớn, so sánh trước/sau đơn giản không nhận diện được tác động; cần thiết kế khác hoặc chỉ báo cáo mối liên hệ. Ưu tiên P1 khi mục tiêu cuối là quyết định có nhân rộng quy trình.

Tự kiểm tra chất lượng sổ giả định bằng bốn câu hỏi: **Giả định có thể bị bác bỏ không? Bằng chứng có nguồn cụ thể không? Tiêu chí đạt/không đạt có kiểm tra được không? Nếu không đạt, kế hoạch phân tích sẽ thay đổi thế nào?**

## 9. Ghi nhớ khi đưa ra khuyến nghị

Một báo cáo đáng tin không chỉ nói “tỷ lệ đúng hẹn giảm 9,0 điểm phần trăm”. Nó phải chỉ rõ **định nghĩa mẫu số**, **các giả định đã được xác thực**, **những bằng chứng cạnh tranh còn thiếu** và **mức độ chắc chắn**. Khi P0 chưa đạt, cần xử lý độ tin cậy của chỉ số trước. Khi P0 đã đạt nhưng chưa phân biệt được các nguyên nhân, nên khuyến nghị **thu thập/kiểm chứng thêm bằng chứng cụ thể**, không khẳng định nguyên nhân hoặc mở rộng can thiệp chỉ từ tương quan.

Trong quy trình DATA_ANALYTICS, danh sách giả định chính là cầu nối giữa câu hỏi kinh doanh và các bước tiếp theo: khám phá dữ liệu bằng Python/R, kiểm định giả thuyết, thiết kế thử nghiệm, phân khúc hoặc dự báo. Viết rõ giả định và tiêu chuẩn kiểm tra từ đầu giúp việc phân tích **có thể lặp lại, có thể phản biện và có cơ sở để ra quyết định**.
