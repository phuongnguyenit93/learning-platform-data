# Thiết lập giả thuyết ban đầu cùng các cách giải thích thay thế

> **Chương:** Câu hỏi kinh doanh  
> **Học phần:** DATA_ANALYTICS — chuyển câu hỏi kinh doanh thành kế hoạch phân tích dữ liệu; dùng Python hoặc R để khám phá dữ liệu, kiểm định giả thuyết, phân tích thử nghiệm, phân khúc và dự báo, rồi đưa ra khuyến nghị có căn cứ.  
> **Mục tiêu:** biết viết một giả thuyết có thể kiểm chứng, chủ động đề xuất những lời giải thích cạnh tranh và thiết kế phép kiểm tra giúp phân biệt chúng.

## 1. Vì sao phải có giả thuyết trước khi phân tích?

Khi một chỉ số kinh doanh thay đổi, người phân tích thường nghe ngay một lời giải thích: “Khách hàng ít quan tâm hơn”, “Chiến dịch quảng cáo kém hiệu quả” hoặc “Website mới khiến khách không mua”. Những nhận định ấy có thể hợp lý, nhưng **sự thay đổi của chỉ số chưa tự chứng minh nguyên nhân**.

Thiết lập giả thuyết là chuyển một lời giải thích ban đầu thành **dự đoán cụ thể về dữ liệu**: nếu lời giải thích đúng, ta mong nhìn thấy điều gì? Những cách giải thích khác có thể cũng tạo ra cùng một kết quả quan sát. Việc liệt kê và đối chiếu chúng giúp hạn chế chọn lọc bằng chứng chỉ để bảo vệ ý kiến ban đầu.

Trong bài này, cần phân biệt ba cấp độ:

| Cấp độ | Ví dụ | Điều có thể kết luận |
|:--|:--|:--|
| **Mô tả** | Tỷ lệ chuyển đổi tháng 6 thấp hơn tháng 5. | Có sự khác biệt trong dữ liệu quan sát. |
| **Liên hệ** | Tỷ lệ chuyển đổi thấp đi khi tỷ trọng lưu lượng quảng cáo tăng. | Hai hiện tượng xuất hiện cùng nhau; có thể liên quan. |
| **Nhân quả** | Thay đổi nội dung quảng cáo *khiến* tỷ lệ chuyển đổi giảm. | Cần thiết kế nhận diện tác động và loại trừ cách giải thích cạnh tranh, thường bằng thử nghiệm phù hợp. |

Một giả thuyết tốt **có thể sai**: nó phải nêu ra dự đoán đủ rõ để dữ liệu có cơ hội bác bỏ, thay vì khẳng định mơ hồ như “marketing có vấn đề”.

## 2. Bắt đầu từ câu hỏi và định nghĩa chỉ số

**Tình huống giả định:** Trưởng nhóm thương mại điện tử hỏi: “Vì sao tỷ lệ chuyển đổi website giảm trong tháng 6/2026, và chúng ta nên kiểm tra điều gì trước?”. Bộ dữ liệu minh họa sau được tạo cho mục đích học tập, không đại diện cho một doanh nghiệp thực.

Để câu hỏi có thể kiểm tra:

- **Đơn vị quan sát:** một phiên truy cập website (*session*) được gán vào kênh đến phiên; một phiên có thể phát sinh tối đa một lượt chuyển đổi theo cách ghi nhận của ví dụ này.
- **Chỉ số chính:** tỷ lệ chuyển đổi phiên = `số phiên có đơn hàng thành công / tổng số phiên hợp lệ × 100%`.
- **Phạm vi:** hai tháng 05/2026 và 06/2026, cùng múi giờ, cùng quy tắc xác định phiên và đơn hàng thành công.
- **Điều cần giải thích:** mức giảm tỷ lệ chuyển đổi chung; số đơn và số phiên được xem xét song song để tránh hiểu sai tỷ lệ.

| Tháng | Kênh | Phiên hợp lệ | Phiên chuyển đổi | Tỷ lệ chuyển đổi |
|:--|:--|--:|--:|--:|
| 05/2026 | Tìm kiếm tự nhiên (Organic) | 10.000 | 600 | 6,0% |
| 05/2026 | Quảng cáo trả phí (Paid) | 10.000 | 400 | 4,0% |
| **05/2026** | **Tất cả** | **20.000** | **1.000** | **5,0%** |
| 06/2026 | Tìm kiếm tự nhiên (Organic) | 7.000 | 420 | 6,0% |
| 06/2026 | Quảng cáo trả phí (Paid) | 18.000 | 630 | 3,5% |
| **06/2026** | **Tất cả** | **25.000** | **1.050** | **4,2%** |

Tỷ lệ chuyển đổi chung giảm từ **5,0% xuống 4,2%**, tức **giảm 0,8 điểm phần trăm** (tương đương giảm tương đối 16%). Tuy vậy, **số phiên chuyển đổi tăng từ 1.000 lên 1.050**. Đây là lý do phải xác định chính xác KPI: “tỷ lệ giảm” không đồng nghĩa “số đơn giảm”.

## 3. Viết giả thuyết ban đầu có thể kiểm chứng

Một khuôn mẫu hữu ích là:

> **Giả thuyết:** [Yếu tố X] liên quan đến [thay đổi Y] trong [nhóm/thời gian] qua [cơ chế dự kiến]. **Nếu đúng, ta kỳ vọng:** [dấu hiệu quan sát cụ thể]. **Nếu không thấy:** [bằng chứng khiến giả thuyết yếu đi].

**G1 — Cơ cấu kênh thay đổi là một phần nguyên nhân khiến tỷ lệ chung giảm.** Kênh Paid vốn có tỷ lệ chuyển đổi thấp hơn Organic. Khi Paid chiếm tỷ trọng lớn hơn, tỷ lệ chung có thể giảm **ngay cả khi chất lượng từng kênh không đổi**.

- **Dự đoán:** Tỷ trọng phiên Paid tháng 6 tăng so với tháng 5; chuẩn hóa tỷ lệ tháng 6 theo tỷ lệ của từng kênh trong tháng 5 sẽ giải thích được một phần mức giảm chung.
- **Dữ liệu cần:** số phiên và số phiên chuyển đổi theo tháng, theo kênh; định nghĩa và cách gán kênh ổn định.
- **Điều làm G1 yếu đi:** tỷ trọng kênh gần như không đổi, hoặc phân rã cho thấy thay đổi cơ cấu đóng góp rất nhỏ.

G1 là một **giả thuyết giải thích**, chưa phải bằng chứng nhân quả về chiến dịch quảng cáo. Nó có thể đúng đồng thời với các giả thuyết khác.

## 4. Chủ động tìm cách giải thích thay thế

Đặt câu hỏi: “Ngoài G1, điều gì khác có thể tạo ra cùng biểu hiện 5,0% → 4,2%?” Mỗi khả năng cần có một phép kiểm chứng riêng.

| Mã | Cách giải thích cạnh tranh | Dấu hiệu dự kiến nếu hợp lý | Cần kiểm tra bằng gì? |
|:--|:--|:--|:--|
| **G2** | **Chất lượng lưu lượng Paid thay đổi** do nguồn quảng cáo, từ khóa, vị trí hiển thị hoặc đối tượng nhắm mục tiêu khác trước. | Tỷ lệ Paid giảm trong một số chiến dịch/nhóm người dùng; nhóm khác ổn định. | Tách theo chiến dịch, thiết bị, người dùng mới/cũ; kiểm tra độ phủ và thay đổi nhắm mục tiêu. |
| **G3** | **Trải nghiệm trang đích hoặc thanh toán** kém hơn. | Tỷ lệ thoát, lỗi và bỏ giỏ tăng sau một lần triển khai, đặc biệt trên nhóm bị ảnh hưởng. | Nhật ký phát hành, phễu chuyển đổi, hiệu suất trang, lỗi thanh toán theo thiết bị/phiên bản. |
| **G4** | **Thiếu hàng, thay đổi giá hoặc ưu đãi** khiến ít phiên mua thành công hơn. | Sản phẩm hết hàng nhiều hơn hoặc tỷ lệ chuyển đổi giảm tập trung ở nhóm sản phẩm bị thay đổi. | Lịch sử tồn kho, giá, voucher và chuyển đổi theo sản phẩm/ngày. |
| **G5** | **Sự cố đo lường** khiến ghi thiếu đơn hoặc ghi thừa phiên. | Độ lệch giữa công cụ analytics với dữ liệu đơn hàng/hệ thống máy chủ tăng đột ngột. | Đối soát mã đơn, tracking events, bộ lọc bot, gắn kênh và thay đổi công cụ đo. |
| **G6** | **Yếu tố thời gian** như ngày lễ, ngày trong tuần, mùa vụ hoặc chương trình khuyến mãi khác nhau. | Chênh lệch biến động theo ngày hoặc giai đoạn; xuất hiện ở cả nhóm không chịu thay đổi website. | So sánh theo lịch, các giai đoạn tương đồng và lịch hoạt động kinh doanh. |

Không nên suy từ “G2 có vẻ đúng” sang “G3–G6 chắc chắn sai”. Ví dụ, cùng lúc có thể tăng tỷ trọng Paid, thay đổi nội dung quảng cáo và xảy ra lỗi thanh toán. Mục tiêu là **thu hẹp lời giải thích bằng chứng cứ**.

## 5. Minh họa: kiểm tra G1 bằng phân rã tỷ lệ chuyển đổi

Ta giữ **tỷ lệ chuyển đổi từng kênh của tháng 5** làm mốc, rồi áp tỷ trọng phiên của tháng 6 vào. Đây là phép chuẩn hóa mô tả, giúp tách thay đổi cơ cấu kênh khỏi thay đổi tỷ lệ **bên trong** mỗi kênh.

**Bước 1 — Tỷ trọng phiên Paid:**

- Tháng 5: `10.000 / 20.000 = 50%`.
- Tháng 6: `18.000 / 25.000 = 72%` (Organic còn 28%).

**Bước 2 — Tỷ lệ tháng 6 nếu từng kênh vẫn giữ hiệu suất tháng 5:**

`28% × 6,0% + 72% × 4,0% = 4,56%`.

**Bước 3 — Phân rã mức giảm 0,8 điểm phần trăm:**

| Thành phần | Công thức | Kết quả |
|:--|:--|--:|
| Thay đổi cơ cấu kênh, lấy tỷ lệ tháng 5 làm mốc | `4,56% − 5,00%` | **−0,44 điểm %** |
| Thay đổi tỷ lệ trong từng kênh, với cơ cấu tháng 6 | `4,20% − 4,56%` | **−0,36 điểm %** |
| Tổng chênh lệch | `4,20% − 5,00%` | **−0,80 điểm %** |

Trong ví dụ, thay đổi cơ cấu giải thích **0,44/0,80 = 55%** mức giảm quan sát theo cách phân rã này. **45% còn lại** gắn với thay đổi tỷ lệ bên trong kênh. Cụ thể, Organic giữ 6,0%, còn Paid giảm từ 4,0% xuống 3,5%.

**Cách diễn giải đúng:** Dữ liệu phù hợp với G1 và cho thấy G1 **không đủ để giải thích toàn bộ** mức giảm. Phân rã là một quy ước kế toán dựa trên tỷ lệ tham chiếu tháng 5; nó **không chứng minh** việc tăng tỷ trọng Paid *gây ra* 55% mức giảm. Tỷ lệ trong từng kênh còn có thể chịu ảnh hưởng bởi cơ cấu người dùng, thời gian, ưu đãi hoặc chất lượng đo lường.

### Tái lập phép tính bằng Python (tùy chọn)

Đoạn mã dùng dữ liệu giả định ở trên và chỉ cần Python chuẩn:

```python
may = {
    "organic": {"sessions": 10_000, "orders": 600},
    "paid": {"sessions": 10_000, "orders": 400},
}
june = {
    "organic": {"sessions": 7_000, "orders": 420},
    "paid": {"sessions": 18_000, "orders": 630},
}

def overall_rate(data):
    return sum(v["orders"] for v in data.values()) / sum(
        v["sessions"] for v in data.values()
    )

may_rate = overall_rate(may)
june_rate = overall_rate(june)
june_sessions = sum(v["sessions"] for v in june.values())

# Giữ tỷ lệ chuyển đổi tháng 5 cho từng kênh,
# nhưng lấy tỷ trọng phiên của tháng 6.
at_june_mix = sum(
    (june[channel]["sessions"] / june_sessions)
    * (may[channel]["orders"] / may[channel]["sessions"])
    for channel in may
)

mix_pp = (at_june_mix - may_rate) * 100
within_pp = (june_rate - at_june_mix) * 100
print(f"Tháng 5: {may_rate:.2%}")             # 5.00%
print(f"Tháng 6, giữ tỷ lệ tháng 5: {at_june_mix:.2%}")  # 4.56%
print(f"Tháng 6 thực tế: {june_rate:.2%}")     # 4.20%
print(f"Cơ cấu: {mix_pp:+.2f} điểm %")         # -0.44 điểm %
print(f"Trong kênh: {within_pp:+.2f} điểm %")   # -0.36 điểm %
```

Trong dự án thật, có thể dùng pandas hoặc R để làm tương tự trên dữ liệu lớn. Trước khi tính, cần xác thực một phiên chỉ được đếm một lần theo quy ước, kênh không bị đổi định nghĩa và mẫu dữ liệu của hai tháng đủ so sánh.

## 6. Từ giả thuyết kinh doanh đến kế hoạch kiểm định

**Giả thuyết giải thích** (G1–G6) hướng dẫn nơi cần điều tra. Khi có đủ dữ liệu, ta mới chuyển một phần của chúng thành **giả thuyết thống kê** với đại lượng cụ thể. Ví dụ, muốn kiểm tra sự khác biệt tỷ lệ chuyển đổi của phiên Paid giữa hai tháng:

- **H₀ (giả thuyết không):** Tỷ lệ chuyển đổi thực của các phiên Paid trong hai giai đoạn là như nhau, sau khi đã áp dụng cùng quy tắc đo lường và xác định tổng thể mục tiêu.
- **H₁ (giả thuyết đối):** Hai tỷ lệ chuyển đổi thực khác nhau.
- **Thống kê quan sát:** tháng 5 là `400/10.000 = 4,0%`; tháng 6 là `630/18.000 = 3,5%`, chênh `−0,5 điểm phần trăm`.

Có thể cân nhắc kiểm định hai tỷ lệ hoặc mô hình hồi quy có các biến kiểm soát phù hợp. Tuy nhiên, **chênh lệch mẫu không tự khẳng định chênh lệch quần thể**, và **kết quả có ý nghĩa thống kê không tự là tác động nhân quả**. Điều kiện độc lập của quan sát có thể không đúng nếu cùng người dùng tạo nhiều phiên; khi đó cần xem xét đơn vị người dùng, cụm phụ thuộc hoặc thiết kế khác.

Một kế hoạch phân tích có thể giao cho nhóm theo trình tự:

1. **Xác minh dữ liệu:** đối soát số phiên, số đơn, trạng thái thanh toán, chênh lệch giữa báo cáo analytics và hệ thống đơn hàng. Nếu số liệu không đáng tin, ưu tiên G5 trước khi kết luận về hành vi khách.
2. **Mô tả và phân đoạn:** tái tạo KPI theo ngày, kênh, chiến dịch, thiết bị và nhóm khách; tính số lượng tuyệt đối lẫn tỷ lệ, không chỉ xem biểu đồ tổng.
3. **Kiểm tra dự đoán của từng G:** lập bảng bằng chứng *ủng hộ / phản bác / chưa đủ* đối với G1–G6; ghi nhận các thay đổi về tracking, giá, tồn kho và website trùng thời điểm.
4. **Ước lượng độ bất định:** chọn phương pháp phù hợp với đơn vị dữ liệu, độ phụ thuộc và số mẫu; báo cáo khoảng tin cậy hoặc độ bất định, không chỉ một giá trị kiểm định.
5. **Đánh giá nhân quả nếu cần quyết định can thiệp:** với thay đổi có thể thử nghiệm, thiết kế A/B ngẫu nhiên cho trang đích hay trải nghiệm mua, xác định trước chỉ số chính, chỉ số bảo vệ và cỡ mẫu. Với dữ liệu quan sát, nêu rõ yếu tố gây nhiễu và giả định nhận diện trước khi dùng mô hình.
6. **Ra khuyến nghị có điều kiện:** nêu quan sát đã chắc, giả thuyết còn mở, phép kiểm chứng tiếp theo và quyết định sẽ thay đổi tùy kết quả.

### Khung ghi chép một giả thuyết

| Trường | Câu hỏi cần điền | Ví dụ G3 |
|:--|:--|:--|
| **Phát biểu** | Nguyên nhân đề xuất là gì? | Thay đổi trang thanh toán có thể làm giảm chuyển đổi trên di động. |
| **Phạm vi** | Nhóm nào, thời gian nào? | Phiên di động trong 06/2026 sau ngày triển khai. |
| **Cơ chế** | Vì sao nguyên nhân có thể ảnh hưởng KPI? | Tăng thời gian tải hoặc lỗi thanh toán dẫn đến bỏ mua. |
| **Dự đoán có thể bác bỏ** | Nếu đúng, cần thấy tín hiệu gì? | Lỗi thanh toán tăng gần thời điểm triển khai, tập trung ở nhóm bị ảnh hưởng. |
| **Giải thích thay thế** | Điều gì khác tạo ra tín hiệu tương tự? | Thay đổi nguồn traffic di động, thiếu hàng hoặc lỗi ghi nhận đơn. |
| **Kiểm tra ưu tiên** | Cần làm gì để phân biệt? | Đối soát log, xem phễu theo phiên bản/thiết bị, cân nhắc A/B nếu an toàn và khả thi. |

## 7. Tránh những bẫy thường gặp

- **Chỉ chọn một câu chuyện hợp ý:** thấy Paid tăng rồi kết luận ngay “Paid làm giảm chuyển đổi”, bỏ qua tỷ lệ chuyển đổi ngay trong Paid cũng đã thay đổi.
- **Không phân biệt điểm phần trăm với phần trăm:** từ 5,0% xuống 4,2% là giảm **0,8 điểm phần trăm**, tương đương **16% tương đối**.
- **Dùng dữ liệu sai cấp độ:** nhiều phiên từ một người dùng có thể làm kiểm định đơn giản đánh giá thấp độ bất định.
- **Coi phép phân rã là nhân quả:** kết quả chuẩn hóa phụ thuộc vào tỷ lệ mốc và cách phân nhóm; nó mô tả đóng góp số học.
- **Bỏ qua thay đổi đo lường:** một lỗi tracking có thể tạo giảm tỷ lệ trên dashboard dù hành vi mua không đổi.
- **Thử rất nhiều cách chia nhóm rồi chỉ báo cáo nhóm “có ý nghĩa”:** làm tăng nguy cơ phát hiện giả. Ghi rõ giả thuyết và chỉ số ưu tiên trước khi kiểm định xác nhận; coi các phát hiện khác là khám phá cần kiểm chứng tiếp.

## 8. Bài tập tự kiểm tra

Trước khi xem gợi ý, hãy viết ngắn ba câu:

1. Phát biểu **một giả thuyết cụ thể** khác G1 nhằm giải thích việc tỷ lệ chuyển đổi Paid giảm từ 4,0% xuống 3,5%.
2. Nêu **hai cách giải thích thay thế** cho giả thuyết ấy; mỗi cách cần một dấu hiệu dữ liệu để kiểm tra.
3. Đề xuất **phép kiểm tra đầu tiên**, nói rõ kết quả nào sẽ làm bạn thay đổi nhận định và đâu là giới hạn kết luận.

**Gợi ý tự đối chiếu (không phải đáp án duy nhất):** Giả thuyết có thể là “lỗi thanh toán trên thiết bị di động tăng sau triển khai, khiến các phiên Paid trên di động ít hoàn tất đơn hơn”. Cách giải thích thay thế gồm “tỷ trọng quảng cáo trên thiết bị di động tăng” và “cơ cấu sản phẩm thiếu hàng thay đổi”. Bước kiểm tra đầu là xem thời điểm phát sinh lỗi thanh toán, tỷ lệ chuyển đổi theo thiết bị và đối soát đơn thực tế. Nếu không thấy lỗi tăng hoặc nhóm không bị triển khai cũng giảm tương tự, giả thuyết ban đầu yếu đi. Kể cả khi lỗi và tỷ lệ chuyển đổi biến động cùng lúc, vẫn cần thiết kế kiểm chứng mạnh hơn trước khi kết luận lỗi *gây ra* toàn bộ mức giảm.

**Điểm cốt lõi:** Một kế hoạch phân tích dữ liệu tốt không bắt đầu bằng việc chọn ngay một công cụ Python/R hay một phép kiểm định. Nó bắt đầu bằng câu hỏi và định nghĩa đo lường rõ ràng, những giả thuyết **có thể bị bác bỏ**, cùng các lời giải thích thay thế được kiểm tra công bằng. Những bước đó quyết định độ tin cậy của khuyến nghị kinh doanh sau cùng.
